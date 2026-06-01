import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from app.db.models.conversation import MessageSenderType # Use the enum from models

class ChatMessageBase(BaseModel):
    sender_type: MessageSenderType
    content: str
    additional_kwargs: Optional[Dict[str, Any]] = Field(default_factory=dict)  # 储存toolcalls
    tool_call_id: Optional[str] = None
    tool_name: Optional[str] = None
    tool_arguments: Optional[str] = None
    tool_call_thought: Optional[str] = None

class ChatMessageCreate(ChatMessageBase):
    conversation_id: uuid.UUID

class ChatMessageUpdate(BaseModel):
    content: Optional[str] = None

class ChatMessageSchema(ChatMessageBase):
    id: uuid.UUID
    conversation_id: uuid.UUID
    sequence_number: int
    timestamp: datetime

    class Config:
        from_attributes = True
        use_enum_values = True 

# --- Conversation Schemas ---

class ConversationBase(BaseModel):
    title: Optional[str] = "新对话"
    additional_data: Optional[Dict[str, Any]] = Field(default_factory=dict)
    review_session_id: int

class ConversationCreate(ConversationBase):
    pass

class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    additional_data: Optional[Dict[str, Any]] = None

# 新增layui侧边栏格式
class ConversationMenuItem(BaseModel):
    """侧边栏对话列表格式"""
    id: str #转化为字符串
    title: str


class ConversationSchema(ConversationBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    chat_messages: List[ChatMessageSchema] = Field(default_factory=list)

    class Config:
        from_attributes = True

class UserQuery(BaseModel):
    query: str

