import os
from docx import Document  
from langchain_core.messages import SystemMessage

from app.ai_components.customLLM import get_llm_instance
from app.ai_components.customPrompts import CustomPrompt
from app.core.config import get_logger, settings
logger = get_logger(__name__)

# 尝试导入 win32com，用于处理 .doc 文件
try:
    import win32com.client as win32
    WIN32COM_AVAILABLE = True
except ImportError:
    WIN32COM_AVAILABLE = False
    logger.warning("未找到 pywin32 库。.doc 文件处理将不可用。")


class RegulationExtractorAI:
    def __init__(self):
        self.llm = get_llm_instance(model_name=settings.LLM_MODEL_NAME_FOR_EXRACTOR,streaming=False)

    def _read_word_document(self, file_path: str) -> str:
        """
        读取指定的Word文档（.docx 或 .doc）并返回其内容。
        对于 .doc 文件，仅在 Windows 系统且安装了 pywin32 和 Microsoft Word 时支持。
        """
        if not os.path.exists(file_path):
            logger.error(f"未找到制度文件: {file_path}")
            raise FileNotFoundError(f"文件不存在: {file_path}")
        file_ext = os.path.splitext(file_path)[1].lower()
        content = ""

        try:
            if file_ext == '.docx':
                doc = Document(file_path)
                content = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
            elif file_ext == '.doc':
                if WIN32COM_AVAILABLE:
                    # 确保路径是绝对路径，以便COM正确处理
                    abs_file_path = os.path.abspath(file_path)
                    word_app = None
                    doc = None
                    try:
                        # 启动 Word 应用程序实例
                        word_app = win32.Dispatch("Word.Application")
                        word_app.Visible = False # 不显示 Word 界面
                        # 打开文档
                        doc = word_app.Documents.Open(abs_file_path, ReadOnly=True)
                        # 读取内容
                        content = doc.Content.Text
                    except Exception as e_com:
                        logger.error(f"使用 win32com 读取 .doc 文件 {file_path} 时出错: {str(e_com)}")
                        raise Exception(f"使用win32com读取.doc文件 {file_path} 时出错: {str(e_com)}。请确保已安装Microsoft Word。")
                    finally:
                        # 关闭文档和Word应用程序
                        if doc:
                            doc.Close(False) # False 表示不保存更改
                        if word_app:
                            word_app.Quit()
                else:
                    logger.error(f"不支持的文件格式: {file_path}。在 Windows 上 .doc 文件需要 pywin32。")
                    raise ValueError(f"不支持的文件格式: {file_path}。请提供.docx 文件")
            else:
                logger.error(f"不支持的制度文件格式: {file_path}。请提供 .docx 或 .doc 文件。")
                raise ValueError(f"不支持的文件格式。请提供.docx或.doc文件: {file_path}")
            
            return content
        except Exception as e:
            logger.error(f"读取 Word 文档 {file_path} 时出错: {str(e)}")
            if isinstance(e, (FileNotFoundError, ValueError)): # 避免重复包装
                raise
            raise Exception(f"读取Word文档 {file_path} 时出错: {str(e)}")


    def extract_regulations_summary(self, document_path: str, topic: str) -> str:
        """
        从Word文档中提取与指定主题相关的规章制度摘要。
        """
        if not topic:
            logger.warning(f"未提供从文档 {document_path} 提取制度的主题。跳过提取。")
            return "" # 如果没有主题，则不进行提取

        try:
            logger.info(f"开始从文档 {document_path} 中提取主题 '{topic}' 的制度")
            document_content = self._read_word_document(document_path)
            if not document_content.strip():
                logger.warning(f"文档 {document_path} 为空。没有内容可提取。")
                return ""

            system_prompt_template = CustomPrompt.REGULATION_EXTRACTOR.value
            formatted_prompt = system_prompt_template.format(
                topic=topic,
                regulation_documents=document_content
            )
            
            messages = [SystemMessage(content=formatted_prompt)]
            
            response = self.llm.invoke(messages) 
            
            if not response:
                logger.warning(f"未收到文档 {document_path} 中主题 '{topic}' 的响应。")
                return ""

            extracted_summary = response 

            logger.info(f"成功从文档 {document_path} 中提取主题 '{topic}' 的制度")
            return extracted_summary

        except FileNotFoundError:
            return f"ERROR: Regulation document file not found at {document_path}."
        except ValueError as ve:
            return f"ERROR: Invalid file format for {document_path}. {str(ve)}"
        except Exception as e:
            logger.error(f"从 {document_path} 提取主题 '{topic}' 的制度失败: {str(e)}")
            return f"ERROR: Failed to extract regulations from {document_path}. Details: {str(e)}"
