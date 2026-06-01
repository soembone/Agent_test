from typing import Optional, List, Any
import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict


# Knowledge schemas
class KnowledgeBase(BaseModel):
    """Knowledge base schema"""
    file_name: str
    file_type: str
    file_path: str
    content: str
    file_size: Optional[int] = None


class KnowledgeCreate(KnowledgeBase):
    """创建知识库条目的schema"""
    embedding: Optional[List[float]] = None


class KnowledgeUpdate(BaseModel):
    """更新知识库条目的schema"""
    file_name: Optional[str] = None
    file_type: Optional[str] = None
    file_path: Optional[str] = None
    content: Optional[str] = None
    embedding: Optional[List[float]] = None
    file_size: Optional[int] = None


class KnowledgeInDBBase(KnowledgeBase):
    """数据库中的知识库条目基础schema"""
    id: uuid.UUID
    embedding: Optional[List[float]] = None
    uploaded_at: datetime
    
    class Config:
        from_attributes=True


class Knowledge(KnowledgeInDBBase):
    """返回给客户端的知识库条目schema"""
    pass


class KnowledgeInDB(KnowledgeInDBBase):
    """存储在数据库中的知识库条目schema"""
    pass


class KnowledgeChunkBase(BaseModel):
    """Knowledge chunk base schema"""
    knowledge_id: uuid.UUID
    chunk_index: int
    content: str


class KnowledgeChunkCreate(KnowledgeChunkBase):
    """创建知识库chunk的schema"""
    embedding: Optional[List[float]] = None


class KnowledgeChunkUpdate(BaseModel):
    """更新知识库chunk的schema"""
    content: Optional[str] = None
    embedding: Optional[List[float]] = None


class KnowledgeChunkInDBBase(KnowledgeChunkBase):
    """数据库中的知识库chunk基础schema"""
    id: uuid.UUID
    embedding: Optional[List[float]] = None
    created_at: datetime
    
    class Config:
        from_attributes=True


class KnowledgeChunk(KnowledgeChunkInDBBase):
    """返回给客户端的知识库chunk schema"""
    pass


class KnowledgeChunkInDB(KnowledgeChunkInDBBase):
    """存储在数据库中的知识库chunk schema"""
    pass

class KnowledgeListResponse(BaseModel):
    """知识库列表响应模型"""
    code: int = 0
    msg: str
    count: int
    data: List[dict]