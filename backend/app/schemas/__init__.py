"""
智能审查应用程序的Pydantic模式

本模块包含应用程序中用于API请求和响应的
所有数据验证和序列化模式。

模式分类：
- 基础响应模式：通用API响应结构
- 认证和用户模式：用户管理和JWT认证
- 审查会话模式：审查会话管理
- 文件处理模式：文件上传、规章制度、数据集
- 风险管理模式：风险项管理
- 对话模式：AI对话和消息处理
- 知识库模式：知识库和知识块管理
- 设置向导模式：系统设置和配置
"""

# Base response schema
from .sch_base_response import BaseResponse

# Authentication and user schemas
from .sch_JWT import Token, TokenData
from .sch_user import (
    User,
    UserBase,
    UserCreate,
    UserUpdate,
    UserInDB,
    UserInDBBase
)

# Review session schemas
from .sch_review_session import (
    ReviewSession,
    ReviewSessionBase,
    ReviewSessionCreate,
    ReviewSessionUpdate,
    ReviewSessionInDBBase,
    ReviewSessionDetail,
    ReviewSessionList
)

# File handling schemas
from .sch_file import (
    FileUploadResponse,
    FileRecord,
    RegulationDocumentBase,
    RegulationDocumentCreate,
    RegulationDocumentSchema,
    DatasetFileBase,
    DatasetFileCreate,
    DatasetFileSchema,
    DatasetTableBase,
    DatasetTableCreate,
    DatasetTableSchema
)

# Risk management schemas
from .sch_risk import (
    RiskItemBase,
    RiskItemCreate,
    RiskItemUpdate,
    RiskItemSchema
)

# Conversation schemas
from .sch_conversation import (
    ChatMessageBase,
    ChatMessageCreate,
    ChatMessageUpdate,
    ChatMessageSchema,
    ConversationBase,
    ConversationCreate,
    ConversationUpdate,
    ConversationMenuItem,
    ConversationSchema,
    UserQuery
)

# Knowledge base schemas
from .sch_knowledge import (
    KnowledgeBase,
    KnowledgeCreate,
    KnowledgeUpdate,
    Knowledge,
    KnowledgeInDB,
    KnowledgeInDBBase,
    KnowledgeChunkBase,
    KnowledgeChunkCreate,
    KnowledgeChunkUpdate,
    KnowledgeChunk,
    KnowledgeChunkInDB,
    KnowledgeChunkInDBBase,
    KnowledgeListResponse
)

# 审查工作流模式
from .sch_langgraph_audit import (
    AuditWorkflowState,
    AuditPlanSchema,
    AuditPlanStepSchema,
    CheckpointInfoSchema,
    WorkflowHistorySchema,
    WorkflowControlRequest,
    WorkflowTriggerRequest
)

# 导入枚举类型
from app.db.models.review_session import ReviewStatus as ReviewStatusEnum
from app.db.models.risk_item import RiskStatus as RiskStatusEnum

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

# 模式元数据
SCHEMA_INFO = {
    "base_schemas": ["BaseResponse"],
    "auth_schemas": ["Token", "TokenData", "User*"],
    "review_schemas": ["ReviewSession*", "ReviewStatus"],
    "file_schemas": ["FileRecord", "RegulationDocument*", "DatasetFile*", "DatasetTable*"],
    "risk_schemas": ["RiskItem*", "RiskStatus"],
    "conversation_schemas": ["ChatMessage*", "Conversation*", "UserQuery"],
    "knowledge_schemas": ["Knowledge*", "KnowledgeChunk*"],
    "setting_schemas": [],
    "total_schemas": 46
}

__all__ = [
    # Base Response
    "BaseResponse",
    # Authentication & JWT
    "Token",
    "TokenData",
    # User schemas
    "User",
    "UserBase",
    "UserCreate",
    "UserUpdate",
    "UserInDB",
    "UserInDBBase",
    # Review Session schemas
    "ReviewSession",
    "ReviewSessionBase",
    "ReviewSessionCreate",
    "ReviewSessionUpdate",
    "ReviewSessionInDBBase",
    "ReviewSessionDetail",
    "ReviewSessionList",
    "ReviewStatusEnum",
    # File schemas
    "FileUploadResponse",
    "FileRecord",
    "RegulationDocumentBase",
    "RegulationDocumentCreate",
    "RegulationDocumentSchema",
    "DatasetFileBase",
    "DatasetFileCreate",
    "DatasetFileSchema",
    "DatasetTableBase",
    "DatasetTableCreate",
    "DatasetTableSchema",
    # Risk schemas
    "RiskItemBase",
    "RiskItemCreate",
    "RiskItemUpdate",
    "RiskItemSchema",
    "RiskStatusEnum",
    # Conversation schemas
    "ChatMessageBase",
    "ChatMessageCreate",
    "ChatMessageUpdate",
    "ChatMessageSchema",
    "ConversationBase",
    "ConversationCreate",
    "ConversationUpdate",
    "ConversationMenuItem",
    "ConversationSchema",
    "UserQuery",
    # Knowledge base schemas
    "KnowledgeBase",
    "KnowledgeCreate",
    "KnowledgeUpdate",
    "Knowledge",
    "KnowledgeInDB",
    "KnowledgeInDBBase",
    "KnowledgeChunkBase",
    "KnowledgeChunkCreate",
    "KnowledgeChunkUpdate",
    "KnowledgeChunk",
    "KnowledgeChunkInDB",
    "KnowledgeChunkInDBBase",
    "KnowledgeListResponse",
    # 审查工作流模式
    "AuditWorkflowState",
    "WorkflowTriggerRequest",
    "AuditPlanSchema",
    "AuditPlanStepSchema",
    "CheckpointInfoSchema",
    "WorkflowHistorySchema",
    "WorkflowControlRequest"
]