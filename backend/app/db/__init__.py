"""
智能审查应用程序数据库包

本包提供全面的数据库功能，包括：
- 所有实体的SQLAlchemy ORM模型
- 具有类型安全的CRUD操作
- 数据库会话管理
- 通过Alembic的迁移支持

架构：
- 通用功能的基类
- 模块化模型定义
- 集中式CRUD管理器
- 连接池和会话处理
"""

# Base classes
from .base_class import Base, CRUDBase

# Database session management
from .db_session import get_db, get_db_context

# Models - Core entities
from .models import (
    User,
    ReviewSession, 
    ReviewStatus,
    RegulationDocument,
    DatasetFile,
    RiskItem,
    RiskStatus,
    Conversation,
    ChatMessage,
    MessageSenderType,
    Knowledge,
    KnowledgeChunk,
)

# CRUD managers - Data access layer
from .crud import (
    user_manager,
    review_session_manager,
    regulation_document_manager,
    dataset_file_manager,
    risk_item_manager,
    conversation_manager,
    chat_message_manager,
    knowledge_manager,
    knowledge_chunk_manager,
)

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

__all__ = [
    # 基类
    "Base",
    "CRUDBase",
    
    # 会话管理
    "get_db",
    "get_db_context",
    
    # 模型 - 用户和会话管理
    "User",
    "ReviewSession",
    "ReviewStatus",
    
    # 模型 - 文档管理
    "RegulationDocument", 
    "DatasetFile",
    
    # 模型 - 风险管理
    "RiskItem",
    "RiskStatus",
    
    # 模型 - 对话管理
    "Conversation",
    "ChatMessage", 
    "MessageSenderType",
    
    # 模型 - 知识库
    "Knowledge",
    "KnowledgeChunk",

    # CRUD管理器
    "user_manager",
    "review_session_manager",
    "regulation_document_manager",
    "dataset_file_manager", 
    "risk_item_manager",
    "conversation_manager",
    "chat_message_manager",
    "knowledge_manager",
    "knowledge_chunk_manager",

]

# 数据库配置信息
DB_INFO = {
    "orm": "SQLAlchemy",
    "migrations": "Alembic", 
    "connection_pool": "启用",
    "models_count": 9,
    "description": "智能审查系统数据库层",
    "features": {
        "async_support": True,
        "connection_pooling": True,
        "migration_support": True,
        "type_safety": True
    }
}