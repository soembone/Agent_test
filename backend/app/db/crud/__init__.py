"""
智能审查应用程序CRUD操作

本模块为智能审查系统中的所有数据库模型
提供CRUD（创建、读取、更新、删除）管理器。

CRUD管理器：
- 用户管理器：用户账户操作
- 审查会话管理器：审查流程CRUD
- 文档管理器：规章制度和数据集文件操作
- 风险管理器：风险项管理
- 对话管理器：消息和对话操作
- 知识库管理器：知识和知识块操作
- 设置管理器：系统配置操作
"""


from .crud_chat_message import chat_message_manager
from .crud_conversation import conversation_manager
from .crud_dataset_file import dataset_file_manager
from .crud_regulation_document import regulation_document_manager
from .crud_review_session import review_session_manager
from .crud_risk_item import risk_item_manager
from .crud_user import user_manager
from .crud_knowledge import knowledge_manager, knowledge_chunk_manager
from .crud_smart_analysis_result import smart_analysis_result as smart_analysis_result_manager
from .crud_report_result import report_result_manager

__all__ = [
    # 用户CRUD
    "user_manager",
    # 审查会话CRUD
    "review_session_manager",
    # 文档CRUD
    "regulation_document_manager",
    "dataset_file_manager",
    # 风险CRUD
    "risk_item_manager",
    # 对话CRUD
    "conversation_manager",
    "chat_message_manager",
    # 知识库CRUD
    "knowledge_manager",
    "knowledge_chunk_manager",
    # 智能分析结果CRUD
    "smart_analysis_result_manager",
    "report_result_manager",
]

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

# CRUD管理器元数据
CRUD_INFO = {
    "total_managers": 9,
    "user_managers": ["user_manager"],
    "content_managers": ["regulation_document_manager", "dataset_file_manager", "knowledge_manager", "knowledge_chunk_manager"],
    "process_managers": ["review_session_manager", "risk_item_manager", "conversation_manager", "chat_message_manager"],
    "config_managers": []
}