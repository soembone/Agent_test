import enum
from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, JSON, UniqueConstraint, Enum as SQLAlchemyEnum, text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
from app.db.base_class import Base
import uuid # For UUIDs

class MessageSenderType(enum.Enum):
    USER = "user"
    AI = "ai"   # AI 生成消息（可能是工具调用请求）
    SYSTEM = "system" 
    TOOL = "tool" # AI 工具调用返回

class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = {'comment': '储存对话的元数据和相关信息'}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_session_id = Column(Integer, ForeignKey("review_sessions.id"), nullable=False)
    title = Column(String, nullable=True) # 对话标题
    additional_data = Column(JSON, nullable=True) 
    created_at = Column(DateTime, server_default=text("date_trunc('second', now())"))
    updated_at = Column(DateTime, server_default=text("date_trunc('second', now())"), onupdate=text("date_trunc('second', now())"))

    review_session = relationship("ReviewSession", back_populates="conversations")
    chat_messages = relationship("ChatMessage", back_populates="conversation", cascade="all, delete-orphan", order_by="ChatMessage.sequence_number")
    risk_items = relationship("RiskItem", back_populates="conversation", cascade="all, delete-orphan")
    
class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        UniqueConstraint('conversation_id', 'sequence_number', name='uq_conversation_sequence'),
        {'comment': '储存对话消息及工具调用信息'}
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id"), nullable=False, index=True)
    sequence_number = Column(Integer, nullable=False) # 消息在对话中的顺序
    sender_type = Column(SQLAlchemyEnum(MessageSenderType), nullable=False)
    content = Column(Text)
    additional_kwargs = Column(JSON, nullable=True) 
    # sender_type 为 "ai" 时，content 存储 AI 回复，additional_kwargs 可能包含工具调用请求的参数

    # sender_type 为 "tool" 时，content 存储工具调用的结果(例如 SQL 查询结果)
    tool_call_id = Column(String, nullable=True) # 工具调用标识,与工具调用请求中的标识对应
    tool_name = Column(String, nullable=True)   # 工具名称
    tool_arguments = Column(Text, nullable=True) # 调用工具的参数，例如 SQL 语句或风险点内容
    tool_call_thought = Column(Text, nullable=True) # AI 对工具调用的思考过程

    timestamp = Column(DateTime, server_default=text("date_trunc('second', now())"))

    conversation = relationship("Conversation", back_populates="chat_messages")
    
    