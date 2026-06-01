"""
智能审查应用程序数据库模型

本模块包含智能审查系统中使用的所有数据库模型，
包括用户管理、审查会话、文档、数据集和对话。

模型分类：
- 用户模型：用户认证和授权
- 审查会话模型：审查流程管理
- 文档模型：规章制度和数据集文件
- 风险模型：风险项管理
- 对话模型：AI聊天和消息
- 知识库模型：知识管理和检索
"""


from .user import User
from .review_session import ReviewSession, ReviewStatus
from .regulation_document import RegulationDocument
from .dataset_file import DatasetFile
from .report_result import ReportResult
from .smart_analysis_result import SmartAnalysisResult
from .risk_item import RiskItem, RiskStatus
from .conversation import Conversation, ChatMessage, MessageSenderType
from .knowledge_base import Knowledge, KnowledgeChunk

__all__ = [
    # 用户模型
    "User",
    # 审查会话模型
    "ReviewSession",
    "ReviewStatus",
    # 文档模型
    "RegulationDocument",
    "DatasetFile",
    # 风险模型
    "RiskItem", 
    "RiskStatus",
    # 对话模型
    "Conversation",
    "ChatMessage",
    "MessageSenderType",
    # 知识库模型
    "Knowledge",
    "KnowledgeChunk"
]

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

# 模型元数据
MODEL_INFO = {
    "total_models": 7,
    "user_models": ["User"],
    "content_models": ["RegulationDocument", "DatasetFile", "Knowledge", "KnowledgeChunk"],
    "process_models": ["ReviewSession", "RiskItem", "Conversation", "ChatMessage"],
    "config_models": [],
    "enums": ["ReviewStatus", "RiskStatus", "MessageSenderType"]
}