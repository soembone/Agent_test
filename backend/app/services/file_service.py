import os
import re
import shutil
import uuid
import html
from typing import Optional, Tuple
from datetime import datetime
import pandas as pd
import pypinyin
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session as SQLAlchemySession

# 文档处理相关导入
import pypandoc
# 移除顶层强制检查，改为在使用时处理，避免因缺少Pandoc导致服务无法启动
# try:
#     pypandoc.get_pandoc_version()
# except Exception as e:
#     raise ImportError(f"Pandoc is not available: {e}")

from app.db.db_session import SessionLocal
from app.schemas.sch_file import DatasetFileCreate
from app.db.crud import dataset_file_manager as crud_dataset_file_object
from app.db.models.review_session import ReviewSession
from app.db.models.dataset_file import DatasetFile
from app.db.models.regulation_document import RegulationDocument
from app.ai_components.regulation_extractor_ai import RegulationExtractorAI
from app.core.config import settings, get_logger

logger = get_logger(__name__)

class FileService:
    """文件服务类，负责处理所有文件相关操作"""
    
    def __init__(self):
        self.regulation_extractor = RegulationExtractorAI()
        self.datasets_db_engine = create_engine(settings.DATABASE_URL_FOR_DATASETS)
        
        # 确保文件存储目录存在
        os.makedirs(settings.REGULATIONS_DIR, exist_ok=True)
        os.makedirs(settings.DATASETS_DIR, exist_ok=True)
    
    # ============ 文件名处理相关方法 ============
    
    def generate_unique_filename(self, original_filename: str) -> str:
        """根据原始文件名生成一个磁盘上唯一的安全文件名"""
        filename_stem, filename_ext = os.path.splitext(original_filename)
        safe_filename_stem = re.sub(r'[^\w\.-]', '_', filename_stem)
        unique_suffix = uuid.uuid4().hex
        if filename_ext and not filename_ext.startswith('.'):
            filename_ext = '.' + filename_ext
        return f"{safe_filename_stem}_{unique_suffix}{filename_ext}"
    
    def _get_original_header_for_db(self, name: str) -> str:
        """获取原始表头作为数据库列名，进行最小化清理"""
        if not isinstance(name, str):
            name = str(name)
        name = name.strip()

        if not name:
            return "unnamed_col"

        # 按字节截断 (PostgreSQL 默认标识符最大长度 NAMEDATALEN 为 64，所以有效长度为63字节)
        byte_limit = 63
        current_bytes = 0
        result_chars = []
        for char in name:
            try:
                char_byte_len = len(char.encode('utf-8'))
            except UnicodeEncodeError:
                continue 
            if current_bytes + char_byte_len > byte_limit:
                break
            result_chars.append(char)
            current_bytes += char_byte_len
        
        cleaned_name = "".join(result_chars)
        
        if not cleaned_name:
             return "unnamed_col" 
        return cleaned_name

    def _clean_name(self, name: str, is_table_name: bool = False) -> str:
        """将字符串清除为有效的PostgreSQL标识符（小写、下划线）"""
        if not isinstance(name, str):
            name = str(name)

        # 转换汉字为拼音首字母 (优化版)
        try:
            # pypinyin 会自动处理混合字符串，保留非中文字符
            pinyin_list = pypinyin.lazy_pinyin(name, style=pypinyin.Style.FIRST_LETTER)
            name_pinyin = "".join(pinyin_list)
        except Exception:
            name_pinyin = name

        # 替换非字母数字字符为下划线
        name_cleaned = re.sub(r'[^\w_]+', '_', name_pinyin)
        name_cleaned = name_cleaned.strip('_')

        if not name_cleaned:
            name_cleaned = "unnamed_col" if not is_table_name else "unnamed_table"

        # 名称前缀
        if not re.match(r'^[a-zA-Z_]', name_cleaned) or name_cleaned[0].isdigit():
            prefix = "tbl_" if is_table_name else "col_"
            name_cleaned = prefix + name_cleaned
        
        name_cleaned = name_cleaned.lower()
        return name_cleaned[:63]

    def _determine_pg_column_type(self, series: pd.Series) -> str:
        """为pandas Series确定合适的PostgreSQL列类型"""
        if pd.api.types.is_integer_dtype(series.dtype):
            return "BIGINT"
        elif pd.api.types.is_float_dtype(series.dtype):
            return "DOUBLE PRECISION"
        elif pd.api.types.is_bool_dtype(series.dtype):
            return "BOOLEAN"
        elif pd.api.types.is_datetime64_any_dtype(series.dtype):
            return "TIMESTAMP WITHOUT TIME ZONE"
        elif pd.api.types.is_string_dtype(series.dtype) or series.dtype == object:
            return "TEXT"
        else:
            return "TEXT"
    
    # ============ 文件保存相关方法 ============
    
    def save_uploaded_file(self, file, target_dir: str, original_filename: str) -> str:
        """保存上传的文件到指定目录"""
        saved_filename = self.generate_unique_filename(original_filename)
        file_location = os.path.join(target_dir, saved_filename)

        try:
            with open(file_location, "wb+") as file_object:
                shutil.copyfileobj(file.file, file_object)
            return file_location
        except Exception as e:
            if os.path.exists(file_location):
                os.remove(file_location)
            raise e
        finally:
            if hasattr(file, 'file'):
                file.file.close()
    
    def cleanup_file(self, file_path: str) -> bool:
        """清理文件，返回是否成功"""
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"已清理文件: {file_path}")
                return True
            except OSError as e:
                logger.error(f"清理文件失败: {e}")
                return False
        return True
    
    # ============ 数据集处理相关方法 ============
    
    def process_dataset_excel_and_ingest_to_db(
        self,
        db: SQLAlchemySession,
        dataset_file_record: DatasetFile,
        excel_file_path: str,
        use_original_header_for_columns: bool = False
    ) -> DatasetFile:
        """处理上传的Excel数据集文件并导入数据库"""
        try:
            df = pd.read_excel(excel_file_path, sheet_name=0)
            if df.empty:
                logger.warning(f"Excel 文件 {excel_file_path} (ID: {dataset_file_record.id}) 为空或第一个工作表为空。")
                raise ValueError(f"Excel sheet (first sheet) in file '{os.path.basename(dataset_file_record.file_name)}' is empty.")
        except Exception as e:
            logger.error(f"读取 Excel 文件 {excel_file_path} (ID: {dataset_file_record.id}) 时出错: {e}")
            raise ValueError(f"Could not read Excel file '{os.path.basename(dataset_file_record.file_name)}'. Details: {str(e)}")

        original_file_name_stem = os.path.splitext(os.path.basename(dataset_file_record.file_name))[0]
        db_table_name_base = f"ds_{dataset_file_record.id}_{original_file_name_stem}"
        db_table_name = self._clean_name(db_table_name_base, is_table_name=True)

        columns_metadata_for_ddl = []
        db_column_definitions_for_create = []
        column_rename_map = {}
        processed_db_col_names = set()

        for original_col_name in df.columns:
            original_col_name_str = str(original_col_name)
            
            if use_original_header_for_columns:
                base_db_col_name = self._get_original_header_for_db(original_col_name_str)
            else:
                base_db_col_name = self._clean_name(original_col_name_str, is_table_name=False)
            
            db_col_name = base_db_col_name
            suffix_counter = 1
            while db_col_name in processed_db_col_names: 
                db_col_name = f"{base_db_col_name}_{suffix_counter}"
                suffix_counter += 1
            processed_db_col_names.add(db_col_name)

            db_col_type = self._determine_pg_column_type(df[original_col_name])
            
            columns_metadata_for_ddl.append({
                "original_name": original_col_name_str,
                "db_name": db_col_name,
                "db_type": db_col_type
            })
            db_column_definitions_for_create.append(f'"{db_col_name}" {db_col_type}')
            column_rename_map[original_col_name] = db_col_name

        df_renamed = df.rename(columns=column_rename_map)

        # 构造DDL语句
        table_comment_for_ddl = f"来自Excel: {os.path.basename(dataset_file_record.file_name)},数据总行数: {len(df_renamed)}"
        create_table_ddl_parts = [f'CREATE TABLE {db_table_name} -- {table_comment_for_ddl}\n(']
        
        if not columns_metadata_for_ddl: 
            create_table_ddl_parts.append('    -- No columns found or processed from Excel sheet.')
        else:
            for i, meta in enumerate(columns_metadata_for_ddl):
                col_comment_for_ddl = f"{meta['original_name']}"
                line = f'    {meta["db_name"]} {meta["db_type"]}'
                if i < len(columns_metadata_for_ddl) - 1:
                    line += ','
                if not use_original_header_for_columns:
                    line += f' -- {col_comment_for_ddl}'
                create_table_ddl_parts.append(line)
        
        create_table_ddl_parts.append(');')
        db_schema_to_store = "\n".join(create_table_ddl_parts)

        # 创建数据集表并插入数据
        datasets_table_created_successfully = False
        with self.datasets_db_engine.connect() as conn:
            transaction = conn.begin()
            try:
                conn.execute(text(f'DROP TABLE IF EXISTS "{db_table_name}"'))
                if not db_column_definitions_for_create:
                     create_table_sql = f'CREATE TABLE "{db_table_name}" ()'
                else:
                     create_table_sql = f'CREATE TABLE "{db_table_name}" ({", ".join(db_column_definitions_for_create)})'
                conn.execute(text(create_table_sql))
                logger.info(f"已在数据集数据库中为 DatasetFile ID {dataset_file_record.id} 创建表 '{db_table_name}'。")
                datasets_table_created_successfully = True
                
                # 添加表注释
                db_table_comment = f"来自EXCEL：{os.path.basename(dataset_file_record.file_name)}, App DatasetFile ID: {dataset_file_record.id}"
                conn.execute(text(f"COMMENT ON TABLE \"{db_table_name}\" IS '{db_table_comment.replace("'", "''")}'"))

                # 添加列注释
                for meta in columns_metadata_for_ddl:
                    col_comment = f"原表列名：{meta['original_name']}"
                    conn.execute(text(f"COMMENT ON COLUMN \"{db_table_name}\".\"{meta['db_name']}\" IS '{col_comment.replace("'", "''")}'"))
                
                if not df_renamed.empty and db_column_definitions_for_create: 
                    df_renamed.to_sql(
                        name=db_table_name, 
                        con=conn, 
                        if_exists='append', 
                        index=False, 
                        chunksize=1000,
                        method='multi'
                    )
                    logger.info(f"数据已插入 '{db_table_name}'。总行数: {len(df_renamed)}")
                elif df_renamed.empty and db_column_definitions_for_create:
                    logger.info(f"'{db_table_name}' 的 Excel 工作表有列但没有数据。已创建空表并存储架构。")
                elif not db_column_definitions_for_create:
                     logger.info(f"'{db_table_name}' 的 Excel 工作表没有列。已创建空表。")
                transaction.commit()
            except Exception as e:
                transaction.rollback()
                logger.error(f"表 '{db_table_name}' (DatasetFile ID {dataset_file_record.id}) 的数据集数据库操作期间出错: {e}")
                raise ValueError(f"Database operation failed for datasets DB: {e}")

        # 更新数据集文件记录
        try:
            dataset_file_record.table_name_in_db = db_table_name
            dataset_file_record.db_schema = db_schema_to_store
            db.add(dataset_file_record)
            db.commit()
            db.refresh(dataset_file_record)
            logger.info(f"DatasetFile 记录 {dataset_file_record.id} 已更新数据库表信息: {db_table_name}")
        except Exception as e:
            db.rollback()
            logger.error(f"在主数据库中更新 DatasetFile 记录 {dataset_file_record.id} 时出错: {e}")
            
            if datasets_table_created_successfully:
                logger.warning(f"DatasetFile {dataset_file_record.id} 的主数据库更新失败。正在尝试从 datasets_db 中删除孤立表 '{db_table_name}'。")
                try:
                    with self.datasets_db_engine.connect() as conn:
                        with conn.begin():
                            conn.execute(text(f'DROP TABLE IF EXISTS "{db_table_name}"'))
                        logger.info(f"成功从 datasets_db 中删除孤立表 '{db_table_name}'。")
                except Exception as e_drop_orphan:
                    logger.error(f"未能从 datasets_db 中删除 DatasetFile {dataset_file_record.id} 的孤立表 '{db_table_name}': {e_drop_orphan}")
            raise ValueError(f"Failed to update dataset metadata in main DB. Error: {str(e)}")

        return dataset_file_record
    
    # ============ 规章文档处理相关方法 ============
    
    def extract_and_save_regulation_summary(
        self,
        db: SQLAlchemySession,
        regulation_document_record: RegulationDocument,
        review_topic: str
    ) -> RegulationDocument:
        """使用AI提取规章文档的内容摘要并保存到数据库"""
        if not regulation_document_record or not regulation_document_record.file_path:
            raise ValueError("Invalid RegulationDocument record or file path.")

        if not review_topic:
            logger.info(f"未为与制度文档 ID {regulation_document_record.id} 相关的会话设置审查主题。")
            raise ValueError("Review topic is not set. Cannot extract summary.")

        try:
            logger.info(f"正在尝试提取制度文档 ID: {regulation_document_record.id} 的摘要，路径: {regulation_document_record.file_path}，主题: {review_topic}")
            summary = self.regulation_extractor.extract_regulations_summary(
                document_path=regulation_document_record.file_path,
                topic=review_topic
            )
            if summary.startswith("ERROR:"):
                 logger.error(f"文档 ID {regulation_document_record.id} 的摘要提取返回错误: {summary}")
                 raise ValueError(f"Summary extraction failed: {summary}") 

            regulation_document_record.content_summary = summary
            db.add(regulation_document_record)
            db.commit()
            db.refresh(regulation_document_record)
            logger.info(f"成功提取并保存制度文档 ID: {regulation_document_record.id} 的摘要")
        except Exception as e:
            db.rollback()
            logger.error(f"处理并保存文档 ID {regulation_document_record.id} 的制度摘要失败: {e}")
            raise         
        return regulation_document_record
    
    # ============ 文件预览相关方法 ============
    
    def preview_dataset_file(self, file_path: str, file_name: str, preview_row_limit: int = 500) -> Tuple[bool, str, str]:
        """
        预览数据集文件
        返回: (是否成功, 消息, HTML内容)
        """
        try:
            df = pd.read_excel(file_path, nrows=preview_row_limit, sheet_name=0)
            df = df.astype(str)

            html_table = df.to_html(index=False, classes="table table-striped table-bordered table-hover table-sm", border=1, escape=True)
            
            num_rows_displayed = len(df)
            preview_message = f"成功预览 {num_rows_displayed} 行数据。"
            if num_rows_displayed >= preview_row_limit:
                preview_message += f" 文件可能包含更多数据，当前最多显示 {preview_row_limit} 行。"
            
            content_html = f"""
            <div class="dataset-preview-content">
                <style>
                    .dataset-preview-content {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Oxygen-Sans, Ubuntu, Cantarell, "Helvetica Neue", sans-serif; margin: 0; padding:10px; line-height: 1.6; color: #333; }}
                    .dataset-preview-content .table-container {{ max-width: 100%; max-height: 65vh; overflow: auto; border: 1px solid #dee2e6; border-radius: .25rem; margin-top: 1rem; }}
                    .dataset-preview-content table {{ width: 100%; margin-bottom: 1rem; color: #212529; border-collapse: collapse; table-layout: auto; }}
                    .dataset-preview-content th, .dataset-preview-content td {{ padding: .5rem .75rem; vertical-align: top; border-top: 1px solid #dee2e6; text-align: left; word-wrap: break-word; white-space: normal; }}
                    .dataset-preview-content thead th {{ vertical-align: bottom; border-bottom: 2px solid #dee2e6; background-color: #f8f9fa; }}
                    .dataset-preview-content .preview-info {{ margin-bottom: 15px; padding: 10px; background-color: #e9ecef; border: 1px solid #ced4da; border-radius: .25rem; font-size: 0.9em; }}
                    .dataset-preview-content h3 {{ margin-top:0; margin-bottom: 10px; font-size: 1.25em; }}
                </style>
                <h3>数据预览: {html.escape(file_name)}</h3>
                <div class="preview-info">{html.escape(preview_message)}</div>
                <div class="table-container">
                    {html_table}
                </div>
            </div>
            """
            return True, "数据预览成功", content_html
        except Exception as e:
            error_html = f"<div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'><p style='margin:0;'>预览数据文件失败: {html.escape(str(e))}</p></div>"
            return False, f"预览数据文件失败: {str(e)}", error_html

    def preview_regulation_document(self, file_path: str, file_name: str) -> Tuple[bool, str, str]:
        """
        预览规章文档
        返回: (是否成功, 消息, HTML内容)
        """
        file_ext = os.path.splitext(file_name.lower())[1]
        
        doc_format = None
        if file_ext and file_ext.startswith('.'):
            potential_format = file_ext[1:]
            if potential_format: 
                doc_format = potential_format

        content_html = ""
        preview_successful = False
        message_to_user = ""

        # 尝试使用 Pandoc 转换
        if doc_format in ['doc', 'docx']: 
            try:
                # 检查 Pandoc 是否可用
                try:
                    pypandoc.get_pandoc_version()
                except OSError:
                    logger.warning("未找到 Pandoc，跳过 doc/docx 转换。")
                    raise RuntimeError("Pandoc not installed")

                pandoc_html_output = pypandoc.convert_file(
                    file_path,
                    'html5',
                    format=doc_format,
                    extra_args=['--wrap=auto', '--reference-doc=none'] 
                )
                content_html = f"""
                <div class="regulation-preview-content">
                    <style>
                        .regulation-preview-content {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Oxygen-Sans, Ubuntu, Cantarell, "Helvetica Neue", sans-serif; margin: 0; padding:10px; line-height: 1.6; color: #333; max-height: 70vh; overflow-y: auto; }}
                        .regulation-preview-content h3 {{ margin-top:0; margin-bottom:10px; font-size: 1.25em; }}
                        .regulation-preview-content table {{ border-collapse: collapse; width: 100%; margin-bottom: 1em; font-size: 0.9em; }}
                        .regulation-preview-content th, .regulation-preview-content td {{ border: 1px solid #ddd; padding: 6px; text-align: left; word-wrap: break-word; }}
                        .regulation-preview-content img {{ max-width: 100%; height: auto; border: 1px solid #ddd; padding: 2px; margin: 5px 0; }}
                        .regulation-preview-content p {{ margin-bottom: 0.8em; }}
                    </style>
                    <h3>文档预览: {html.escape(file_name)}</h3>
                    <div>
                        {pandoc_html_output}
                    </div>
                </div>
                """
                preview_successful = True
                message_to_user = "文档预览已生成。"
            except Exception as e:
                logger.error(f"使用 Pandoc 转换文档 {file_name} (格式: {doc_format}) 时出错: {e}")
        
        # 回退到纯文本预览
        if not preview_successful:
            try:
                plain_text_content = ""
                with open(file_path, "rb") as f_bin:
                    raw_bytes = f_bin.read()
                    try:
                        plain_text_content = raw_bytes.decode('utf-8')
                    except UnicodeDecodeError:
                        try:
                            plain_text_content = raw_bytes.decode('gbk', errors='replace') 
                        except UnicodeDecodeError:
                            plain_text_content = raw_bytes.decode('latin-1', errors='replace')

                escaped_text = html.escape(plain_text_content)
                
                content_html = f"""
                <div class="regulation-preview-content text-fallback">
                    <style>
                        .regulation-preview-content.text-fallback {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Oxygen-Sans, Ubuntu, Cantarell, "Helvetica Neue", sans-serif; margin: 0; padding:10px; line-height: 1.6; color: #333; max-height: 70vh; overflow-y: auto;}}
                        .regulation-preview-content.text-fallback h3 {{ margin-top:0; margin-bottom:10px; font-size: 1.25em; }}
                        .regulation-preview-content.text-fallback pre {{ white-space: pre-wrap; word-wrap: break-word; background-color: #f8f9fa; padding: 15px; border: 1px solid #dee2e6; border-radius: 4px; font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, Courier, monospace; font-size: 0.9em;}}
                        .regulation-preview-content.text-fallback .preview-info {{ margin-bottom: 15px; padding: 10px; background-color: #fff3cd; border: 1px solid #ffeeba; color: #856404; border-radius: .25rem; font-size: 0.9em; }}
                    </style>
                    <h3>文档预览 (纯文本): {html.escape(file_name)}</h3>
                    <div class="preview-info">文档已显示为纯文本。</div>
                    <pre>{escaped_text}</pre>
                </div>
                """
                preview_successful = True
                message_to_user = "文档已作为纯文本预览。"
            except Exception as e_read:
                error_html = f"<div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'><p style='margin:0;'>无法预览文件 '{html.escape(file_name)}'。读取文件内容时发生错误: {html.escape(str(e_read))}</p></div>"
                return False, "无法预览文件", error_html
        
        if preview_successful:
            return True, message_to_user, content_html
        else:
            error_html = f"<div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'><p style='margin:0;'>无法预览文件 '{html.escape(file_name)}'。未知预览错误。</p></div>"
            return False, "无法预览文件", error_html


# 创建全局文件服务实例
file_service = FileService()

if __name__ == "__main__":
    def run_standalone_ingestion():
        """独立数据集导入脚本"""
        logger.info("正在启动独立数据集摄取脚本。")

        excel_file_path = input("Enter the full path to the Excel dataset file: ").strip()
        if not os.path.exists(excel_file_path):
            logger.error(f"未找到文件: {excel_file_path}")
            return
        if not excel_file_path.lower().endswith(('.xlsx', '.xls')):
            logger.error("无效的文件类型。请提供 Excel 文件 (.xlsx 或 .xls)。")
            return

        review_session_id_str = input("Enter the ID of an existing Review Session: ").strip()
        try:
            review_session_id = int(review_session_id_str)
        except ValueError:
            logger.error(f"无效的审查会话 ID: '{review_session_id_str}'。必须是整数。")
            return

        db_main_app = SessionLocal()
        dataset_file_record_db = None
        try:
            existing_session = db_main_app.query(ReviewSession).filter(ReviewSession.id == review_session_id).first()
            if not existing_session:
                logger.error(f"数据库中未找到ID为 {review_session_id} 的审查会话。")
                return

            logger.info(f"正在使用审查会话ID: {review_session_id} 处理文件: {excel_file_path}")

            file_name = os.path.basename(excel_file_path)
            dataset_create_schema = DatasetFileCreate(file_name=file_name, file_type="excel")
            
            dataset_file_record_db = crud_dataset_file_object.create_for_review_session(
                db=db_main_app,
                obj_in=dataset_create_schema,
                review_session_id=review_session_id,
                file_path=excel_file_path 
            )
            logger.info(f"已创建数据集文件记录，ID: {dataset_file_record_db.id}")

            updated_dataset_file_record = file_service.process_dataset_excel_and_ingest_to_db(
                db=db_main_app,
                dataset_file_record=dataset_file_record_db,
                excel_file_path=excel_file_path,
                use_original_header_for_columns=True
            )
            
            logger.info(f"成功处理并摄入数据集文件ID: {updated_dataset_file_record.id} 的数据")
            logger.info(f"数据集已存储在表: '{updated_dataset_file_record.table_name_in_db}'")

        except Exception as e:
            logger.error(f"发生错误: {e}", exc_info=True)
            if db_main_app.is_active:
                db_main_app.rollback()
        finally:
            if db_main_app:
                db_main_app.close()
            logger.info("独立数据集导入脚本执行完成。")

    run_standalone_ingestion()