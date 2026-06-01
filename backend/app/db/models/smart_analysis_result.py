from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON, text
from sqlalchemy.orm import relationship
from app.db.base_class import Base

class SmartAnalysisResult(Base):
    __tablename__ = "smart_analysis_results"
    __table_args__ = {'comment': 'Stores smart analysis results including generated SQL and charts'}

    id = Column(Integer, primary_key=True, index=True)
    review_session_id = Column(Integer, ForeignKey("review_sessions.id", ondelete="CASCADE"), nullable=False)
    query = Column(Text, nullable=False, comment="用户查询语句")
    sql_query = Column(Text, nullable=False, comment="生成的SQL语句")
    echarts_option = Column(JSON, nullable=False, comment="ECharts配置项")
    
    created_at = Column(DateTime, server_default=text("date_trunc('second', now())"))
    updated_at = Column(DateTime, onupdate=text("date_trunc('second', now())"))

    review_session = relationship("ReviewSession", backref="analysis_results")
