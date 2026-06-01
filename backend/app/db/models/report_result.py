from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON, text
from sqlalchemy.orm import relationship
from app.db.base_class import Base

class ReportResult(Base):
    __tablename__ = "report_results"
    __table_args__ = {'comment': 'Stores generated supervision reports'}

    id = Column(Integer, primary_key=True, index=True)
    review_session_id = Column(Integer, ForeignKey("review_sessions.id", ondelete="CASCADE"), nullable=False)
    query = Column(Text, nullable=False, comment="用户指导意见")
    title = Column(String, nullable=True, comment="报告标题")
    markdown_content = Column(Text, nullable=False, comment="Markdown格式内容")
    report_data = Column(JSON, nullable=False, comment="结构化报告数据")
    
    created_at = Column(DateTime, server_default=text("date_trunc('second', now())"))
    updated_at = Column(DateTime, onupdate=text("date_trunc('second', now())"))

    review_session = relationship("ReviewSession", backref="report_results")
