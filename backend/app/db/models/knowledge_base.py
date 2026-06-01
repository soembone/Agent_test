from sqlalchemy import Column, String, DateTime, Text, Integer, text, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid

from app.db.base_class import Base

class Knowledge(Base):
    __tablename__ = "knowledge"
    __tableargs__ = {'comment': 'Stores knowledge base entries including documents and their chunks'}
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    file_name = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    file_path = Column(String, nullable=False)  # 存储在服务器上的相对路径
    content = Column(Text, nullable=False)
    embedding = Column(JSON)  # 存储向量嵌入
    uploaded_at = Column(DateTime, server_default=text("date_trunc('second', now())"))
    file_size = Column(Integer)

    chunks = relationship("KnowledgeChunk", back_populates="knowledge", cascade="all, delete-orphan")

class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __tableargs__ = {'comment': 'Stores chunks of knowledge documents for efficient retrieval and embedding'}
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    embedding = Column(JSON)  # 存储向量嵌入
    created_at = Column(DateTime, server_default=text("date_trunc('second', now())"))

    knowledge_id = Column(UUID(as_uuid=True), ForeignKey("knowledge.id"), nullable=False)
    knowledge = relationship("Knowledge", back_populates="chunks")