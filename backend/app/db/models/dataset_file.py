from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text, JSON, text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base_class import Base

class DatasetFile(Base): #单sheet文件
    __tablename__ = "dataset_files"
    __table_args__ = {'comment': 'Stores information about dataset files'}

    id = Column(Integer, primary_key=True, index=True)
    file_name = Column(String, nullable=False)
    file_path = Column(String, nullable=False) # 存储在服务器上的相对路径或完整路径
    file_type = Column(String, nullable=True) 
    uploaded_at = Column(DateTime, server_default=text("date_trunc('second', now())"))
    db_schema = Column(Text, nullable=True) # 解析后生成的数据库 schema，存储为 CREATE TABLE DDL 语句字符串，包含表和列注释，或错误信息。
    table_name_in_db = Column(String, nullable=True) # 在 PostgreSQL 中为此数据文件创建的表名

    review_session_id = Column(Integer, ForeignKey("review_sessions.id"), nullable=False)
    review_session = relationship("ReviewSession", back_populates="dataset_files")
