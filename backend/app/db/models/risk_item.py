from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, Enum, Boolean, text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
from app.db.base_class import Base
import enum

class RiskStatus(str, enum.Enum):
    PENDING = "未处置"
    MANUSCRIPT = "形成底稿"
    VERIFIED = "人工核实"
    REJECTED = "忽略"
    ACCEPTED = "移交线索"

class RiskItem(Base):
    __tablename__ = "risk_items"
    __table_args__ = {'comment': 'Stores risk items identified during the review process'}

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False) # 风险点描述
    status = Column(Enum(RiskStatus), default=RiskStatus.PENDING)
    created_at = Column(DateTime, server_default=text("date_trunc('second', now())"))
    updated_at = Column(DateTime, onupdate=text("date_trunc('second', now())"))

    # 新增字段
    category = Column(String, nullable=True, comment="问题类别")
    company = Column(String, nullable=True, comment="相关单位")
    amount = Column(String, nullable=True, comment="涉及金额")
    is_rectified = Column(String, nullable=True, comment="是否整改")
    deadline = Column(String, nullable=True, comment="整改时限")
    rectification_measures = Column(Text, nullable=True, comment="整改措施")

    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id"), nullable=True)
    conversation = relationship("Conversation", back_populates="risk_items")
    
    review_session_id = Column(Integer, ForeignKey("review_sessions.id"), nullable=False)
    review_session = relationship("ReviewSession", back_populates="risk_items")