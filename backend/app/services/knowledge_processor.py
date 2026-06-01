import os
from typing import List, Dict, Any
from docx import Document as DocxDocument
from PyPDF2 import PdfReader
import openpyxl
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document as LangChainDocument

# 导入 win32com，处理 .doc 文件
try:
    import win32com.client as win32
    WIN32COM_AVAILABLE = True
except ImportError:
    WIN32COM_AVAILABLE = False
    raise ImportError("需要安装pywin32库来处理DOC文件: pip install pywin32")

# 导入自定义嵌入模型
from app.ai_components.customEmbedding import get_embedding_instance

from app.core.config import get_logger
logger = get_logger(__name__)

class KnowledgeProcessor:
    def __init__(self):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len
        )
        # 使用自定义的SiliconFlow嵌入模型
        self.embeddings = get_embedding_instance()

    def convert_doc_to_docx(self, doc_file_path: str, output_dir: str = None) -> str:
        """
        将DOC文件转换为DOCX格式
        """
        if not WIN32COM_AVAILABLE:
            raise Exception("需要安装pywin32库来转换DOC文件")
        
        if not os.path.exists(doc_file_path):
            raise FileNotFoundError(f"DOC文件不存在: {doc_file_path}")
        
        # 确保路径是绝对路径并标准化
        abs_doc_path = os.path.abspath(doc_file_path)
        
        # 确定输出目录和文件名
        if output_dir is None:
            output_dir = os.path.dirname(abs_doc_path)
        
        # 确保输出目录存在且是绝对路径
        abs_output_dir = os.path.abspath(output_dir)
        os.makedirs(abs_output_dir, exist_ok=True)
        
        # 获取原始文件名的基本部分（不含扩展名）
        doc_filename_base = os.path.splitext(os.path.basename(abs_doc_path))[0]
        
        # 生成唯一的DOCX文件名
        docx_filename = doc_filename_base + '.docx'
        docx_file_path = os.path.join(abs_output_dir, docx_filename)
        abs_docx_path = os.path.abspath(docx_file_path)
        
        word_app = None
        doc = None
        
        try:
            logger.debug(f"开始转换DOC文件: {abs_docx_path}")
            
            # 启动Word应用程序
            word_app = win32.Dispatch("Word.Application")
            word_app.Visible = False
            word_app.DisplayAlerts = 0  # 禁用所有警告对话框
            
            # 设置Word应用程序选项
            word_app.Options.DoNotPromptForConvert = True
            word_app.Options.ConfirmConversions = False
            
            # 使用标准化路径格式
            normalized_doc_path = abs_doc_path.replace('/', '\\')
            normalized_docx_path = abs_docx_path.replace('/', '\\')
            
            # 检查路径长度
            if len(normalized_doc_path) > 255:
                raise Exception(f"文件路径过长: {len(normalized_doc_path)} 字符")
            
            # 打开DOC文件，使用更详细的参数
            try:
                doc = word_app.Documents.Open(
                    FileName=normalized_doc_path,
                    ConfirmConversions=False,
                    ReadOnly=True,
                    AddToRecentFiles=False,
                    Revert=False,
                    Format=0,  # wdOpenFormatAuto
                    Visible=False,
                    OpenAndRepair=True  # 尝试修复损坏的文档
                )
            except Exception as e:
                logger.error(f"打开DOC文件失败: {str(e)}")
                raise Exception(f"无法打开DOC文件: {str(e)}")
            
            # 如果目标文件已存在，先删除
            if os.path.exists(normalized_docx_path):
                try:
                    os.remove(normalized_docx_path)
                    logger.debug(f"已删除现有目标文件: {normalized_docx_path}")
                except Exception as e:
                    logger.warning(f"删除现有目标文件失败: {str(e)}")
            
            # 保存为DOCX格式
            try:
                doc.SaveAs2(
                    FileName=normalized_docx_path,
                    FileFormat=12,  # 表示DOCX格式
                    EmbedTrueTypeFonts=False,
                    SaveNativePictureFormat=False,
                    SaveFormsData=False
                )
            except Exception as e:
                logger.error(f"保存DOCX文件失败: {str(e)}")
                raise Exception(f"保存DOCX文件失败: {str(e)}")
            
            # 验证文件大小
            file_size = os.path.getsize(abs_docx_path)
            if file_size == 0:
                raise Exception("转换后的DOCX文件为空")
            
            logger.info(f"DOC文件转换成功: {abs_docx_path} (大小: {file_size} bytes)")
            return abs_docx_path
            
        except Exception as e:
            logger.error(f"DOC文件转换失败: {abs_doc_path}")
            logger.error(f"错误详情: {str(e)}")
            
            # 删除不完整的转换文件
            if os.path.exists(abs_docx_path):
                try:
                    os.remove(abs_docx_path)
                    logger.debug(f"已删除不完整的转换文件: {abs_docx_path}")
                except Exception as cleanup_error:
                    logger.warning(f"删除不完整文件失败: {str(cleanup_error)}")
            
            # 重新抛出更详细的错误信息
            error_msg = f"DOC文件转换为DOCX失败: {str(e)}"
            if "文件名" in str(e) or "路径" in str(e):
                error_msg += f"\n源文件路径: {abs_doc_path}"
                error_msg += f"\n目标文件路径: {abs_docx_path}"
            raise Exception(error_msg)
            
        finally:
            # 清理资源
            if doc:
                doc.Close(SaveChanges=False)
            if word_app:
                word_app.Quit()

    def extract_text(self, file_path: str, file_type: str) -> str:
        """从文件中提取文本内容"""
        try:
            file_type_lower = file_type.lower()
            
            if file_type_lower == 'pdf':
                return self._extract_from_pdf(file_path)
            elif file_type_lower in ['docx', 'doc']:
                return self._extract_from_docx(file_path)
            elif file_type_lower in ['xlsx', 'xls']:
                return self._extract_from_excel(file_path)
            elif file_type_lower == 'txt':
                return self._extract_from_txt(file_path)
            else:
                raise ValueError(f"不支持的文件类型: {file_type}")
        except Exception as e:
            logger.error(f"文本提取失败 - 文件: {file_path}, 类型: {file_type}, 错误: {str(e)}")
            raise Exception(f"文本提取失败: {str(e)}")
    
    def _extract_from_pdf(self, file_path: str) -> str:
        """从PDF提取文本"""
        with open(file_path, 'rb') as file:
            reader = PdfReader(file)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
        return text.strip()
    
    def _extract_from_docx(self, file_path: str) -> str:
        """从DOCX提取文本"""
        try:
            doc = DocxDocument(file_path)
            text = ""
            
            # 提取段落文本
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"

            # 提取表格内容
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        row_text.append(cell.text.strip())
                    text += "\t".join(row_text) + "\n"
            
            return text.strip()
            
        except Exception as e:
            logger.error(f"DOCX文本提取失败: {file_path}, 错误: {str(e)}")
            raise Exception(f"DOCX文本提取失败: {str(e)}")
   
    def _extract_from_excel(self, file_path: str) -> str:
        """从Excel提取文本"""
        wb = openpyxl.load_workbook(file_path)
        text = ""
        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]
            text += f"工作表: {sheet_name}\n"
            for row in sheet.iter_rows(values_only=True):
                row_text = "\t".join([str(cell) if cell is not None else "" for cell in row])
                if row_text.strip():
                    text += row_text + "\n"
            text += "\n"
        return text.strip()
    
    def _extract_from_txt(self, file_path: str) -> str:
        """从TXT提取文本"""
        # 尝试多种编码
        encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as file:
                    return file.read()
            except UnicodeDecodeError:
                continue
        
        # 所有编码都失败，使用utf-8并忽略错误
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
            return file.read()
    
    def split_text(self, text: str) -> List[str]:
        """将文本分割成块"""
        if not text or not text.strip():
            return []
        docs = [LangChainDocument(page_content=text)]
        splits = self.text_splitter.split_documents(docs)
        return [split.page_content for split in splits]
    
    async def generate_embeddings_async(self, texts: List[str]) -> List[List[float]]:
        """异步生成文本嵌入向量"""
        if not texts:
            return []
        try:
            # 使用自定义SiliconFlow嵌入模型的异步方法
            embeddings = await self.embeddings.aembed_documents(texts)
            return embeddings
        except Exception as e:
            raise Exception(f"异步嵌入生成失败: {str(e)}")
    
    async def generate_query_embedding_async(self, query: str) -> List[float]:
        """异步为查询文本生成嵌入向量"""
        if not query or not query.strip():
            raise ValueError("查询文本不能为空")
        try:
            embedding = await self.embeddings.aembed_query(query)
            return embedding
        except Exception as e:
            raise Exception(f"异步查询嵌入生成失败: {str(e)}")
    
    async def process_document_async(self, file_path: str, file_type: str) -> Dict[str, Any]:
        """异步完整处理文档：提取文本、分割、生成嵌入"""
        try:
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"文件不存在: {file_path}")
            
            # 1. 提取文本
            text = self.extract_text(file_path, file_type)
            
            # 2. 分割文本
            text_chunks = self.split_text(text)
            
            # 3. 异步生成嵌入
            embeddings = await self.generate_embeddings_async(text_chunks)
            
            return {
                "text": text,
                "chunks": text_chunks,
                "embeddings": embeddings,
                "chunk_count": len(text_chunks)
            }
        except Exception as e:
            logger.error(f"异步文档处理失败: {file_path}, 错误: {str(e)}")
            raise Exception(f"异步文档处理失败: {str(e)}")