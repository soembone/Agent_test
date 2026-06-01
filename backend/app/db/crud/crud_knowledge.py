from typing import List, Optional
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.db.base_class import CRUDBase
from app.db.models.knowledge_base import Knowledge, KnowledgeChunk
from app.schemas.sch_knowledge import (
    KnowledgeCreate, KnowledgeUpdate,
    KnowledgeChunkCreate, KnowledgeChunkUpdate
)

from app.core.config import get_logger
logger = get_logger(__name__)


class CRUDKnowledge(CRUDBase[Knowledge, KnowledgeCreate, KnowledgeUpdate]):
    def get_by_file_name(self, db: Session, *, file_name: str) -> Optional[Knowledge]:
        """根据文件名获取知识库条目"""
        return db.query(self.model).filter(Knowledge.file_name == file_name).first()
    
    def get_by_file_path(self, db: Session, *, file_path: str) -> Optional[Knowledge]:
        """根据文件路径获取知识库条目"""
        return db.query(self.model).filter(Knowledge.file_path == file_path).first()
    
    def get_multi_by_file_type(
        self, db: Session, *, file_type: str, skip: int = 0, limit: int = 100
    ) -> List[Knowledge]:
        """根据文件类型获取知识库条目列表"""
        return (
            db.query(self.model)
            .filter(Knowledge.file_type == file_type)
            .order_by(Knowledge.uploaded_at)
            .offset(skip)
            .limit(limit)
            .all()
        )
    
    def search_by_content(
        self, db: Session, *, search_term: str, skip: int = 0, limit: int = 100
    ) -> List[Knowledge]:
        """根据内容搜索知识库条目"""
        return (
            db.query(self.model)
            .filter(Knowledge.content.ilike(f"%{search_term}%"))
            .order_by(Knowledge.uploaded_at)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_all_with_basic_info(self, db: Session) -> List[Knowledge]:
        """获取所有知识的基本信息"""
        return db.query(self.model).order_by(Knowledge.uploaded_at.desc()).all()
    
    def get_multi(
        self, db: Session, *, skip: int = 0, limit: int = 100
    ) -> List[Knowledge]:
        """获取多个知识记录（重写父类方法）"""
        return (
            db.query(self.model)
            .order_by(Knowledge.uploaded_at) 
            .offset(skip)
            .limit(limit)
            .all()
        )


class CRUDKnowledgeChunk(CRUDBase[KnowledgeChunk, KnowledgeChunkCreate, KnowledgeChunkUpdate]):
    def get_total_count(self, db: Session) -> int:
        """获取所有chunk的总数"""
        return db.query(self.model).count()
    
    def get_multi_by_knowledge(
        self, db: Session, *, knowledge_id: uuid.UUID, skip: int = 0, limit: int = 100
    ) -> List[KnowledgeChunk]:
        """根据文档ID获取所有chunk"""
        return (
            db.query(self.model)
            .filter(KnowledgeChunk.knowledge_id == knowledge_id)
            .order_by(KnowledgeChunk.chunk_index)
            .offset(skip)
            .limit(limit)
            .all()
        )
    
    def get_by_knowledge_and_index(
        self, db: Session, *, knowledge_id: uuid.UUID, chunk_index: int
    ) -> Optional[KnowledgeChunk]:
        """根据文档ID和chunk索引获取特定chunk"""
        return db.query(self.model).filter(
            and_(
                KnowledgeChunk.knowledge_id == knowledge_id,
                KnowledgeChunk.chunk_index == chunk_index
            )
        ).first()
    
    def delete_by_knowledge(self, db: Session, *, knowledge_id: uuid.UUID) -> int:
        """删除指定文档的所有chunk，返回删除的数量"""
        result = db.query(self.model).filter(
            KnowledgeChunk.knowledge_id == knowledge_id
        ).delete()
        db.commit()
        return result
    
    def get_chunks_with_embeddings(
        self, db: Session, *, knowledge_id: uuid.UUID = None
    ) -> List[KnowledgeChunk]:
        """获取有embedding的chunk，可选择指定文档"""
        query = db.query(self.model).filter(KnowledgeChunk.embedding.isnot(None))
        if knowledge_id:
            query = query.filter(KnowledgeChunk.knowledge_id == knowledge_id)
        return query.all()
    
    def search_by_content(
        self, db: Session, *, search_term: str, knowledge_id: uuid.UUID = None,
        skip: int = 0, limit: int = 100
    ) -> List[KnowledgeChunk]:
        """在chunk内容中搜索，可选择指定文档"""
        query = db.query(self.model).filter(
            KnowledgeChunk.content.ilike(f"%{search_term}%")
        )
        if knowledge_id:
            query = query.filter(KnowledgeChunk.knowledge_id == knowledge_id)
        return query.offset(skip).limit(limit).all()

    def get_all_with_embeddings(self, db: Session) -> List[KnowledgeChunk]:
        """获取所有包含嵌入向量的chunk"""
        return db.query(self.model).filter(KnowledgeChunk.embedding.isnot(None)).all()

    def create_multiple(self, db: Session, *, chunks_data: List[KnowledgeChunkCreate]) -> List[KnowledgeChunk]:
        """批量创建chunk"""
        chunks = []
        for chunk_data in chunks_data:
            chunk = self.model(**chunk_data.dict())
            db.add(chunk)
            chunks.append(chunk)
        db.commit()
        for chunk in chunks:
            db.refresh(chunk)
        return chunks


# 创建CRUD实例
knowledge_manager = CRUDKnowledge(Knowledge)
knowledge_chunk_manager = CRUDKnowledgeChunk(KnowledgeChunk)