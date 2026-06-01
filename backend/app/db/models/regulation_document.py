from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text, text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base_class import Base

class RegulationDocument(Base):
    __tablename__ = "regulation_documents"
    __table_args__ = {'comment': 'Stores information about regulation documents'}

    id = Column(Integer, primary_key=True, index=True)
    file_name = Column(String, nullable=False)
    file_path = Column(String, nullable=False) # 存储在服务器上的相对路径或完整路径
    file_type = Column(String, nullable=True) # 例如 "word"
    uploaded_at = Column(DateTime, server_default=text("date_trunc('second', now())"))
    content_summary = Column(Text, nullable=True) # AI 提炼总结

    review_session_id = Column(Integer, ForeignKey("review_sessions.id"), nullable=False)
    review_session = relationship("ReviewSession", back_populates="regulation_documents")