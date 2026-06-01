import os
import uuid
from typing import List, Dict, Any, Optional
from venv import logger
from sqlalchemy.orm import Session
from sklearn.metrics.pairwise import cosine_similarity

import sys
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
sys.path.insert(0, project_root)

from app.db.crud.crud_knowledge import knowledge_manager, knowledge_chunk_manager
from app.schemas.sch_knowledge import KnowledgeCreate, KnowledgeChunkCreate
from app.services.knowledge_processor import KnowledgeProcessor
from app.core.config import get_logger
logger = get_logger(__name__)


class KnowledgeBase:
    def __init__(self):
        self.processor = KnowledgeProcessor()
    
    async def add_knowledge_async(self, file_path: str, filename: str, file_type: str, db: Session) -> str:
        """异步添加知识到知识库"""
        try:
            # 检查文件是否已存在（使用最终的文件名）
            existing_doc = knowledge_manager.get_by_file_name(db, file_name=filename)
            if existing_doc:
                raise Exception(f"文件 {filename} 已存在")
            
            # 验证文件是否存在
            if not os.path.exists(file_path):
                raise Exception(f"文件不存在: {file_path}")
            
            # 异步处理知识
            result = await self.processor.process_document_async(file_path, file_type)
            
            # 获取文件大小
            file_size = os.path.getsize(file_path)
            
            # 创建知识记录
            knowledge_data = KnowledgeCreate(
                file_name=filename,
                file_type=file_type,
                file_path=file_path,
                content=result["text"],
                file_size=file_size
            )
            knowledge = knowledge_manager.create(db, obj_in=knowledge_data)
            
            # 批量创建知识块
            chunks_data = []
            for i, (chunk, embedding) in enumerate(zip(result["chunks"], result["embeddings"])):
                chunk_data = KnowledgeChunkCreate(
                    knowledge_id=knowledge.id,
                    chunk_index=i,
                    content=chunk,
                    embedding=embedding
                )
                chunks_data.append(chunk_data)
            
            knowledge_chunk_manager.create_multiple(db, chunks_data=chunks_data)
            
            logger.info(f"知识添加成功: {filename} (类型: {file_type}, ID: {knowledge.id})")
            return str(knowledge.id)
            
        except Exception as e:
            db.rollback()
            # 如果处理失败，清理可能残留的文件
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"处理失败，已清理文件: {file_path}")
                except:
                    pass
            raise Exception(f"异步知识添加失败: {str(e)}")
    
    async def search_similar_async(self, query: str, db: Session, top_k: int = 5) -> List[Dict[str, Any]]:
        """异步搜索相似片段"""
        try:
            # 异步生成查询嵌入
            query_embedding = await self.processor.generate_query_embedding_async(query)
            
            # 获取所有包含嵌入的知识块
            chunks = knowledge_chunk_manager.get_all_with_embeddings(db)
            
            if not chunks:
                return []
            
            # 计算相似度
            similarities = []
            for chunk in chunks:
                chunk_embedding = chunk.embedding
                if chunk_embedding:
                    similarity = cosine_similarity(
                        [query_embedding], [chunk_embedding]
                    )[0][0]
                    similarities.append({
                        'chunk': chunk,
                        'similarity': similarity
                    })
            
            # 排序并返回前k个结果
            similarities.sort(key=lambda x: x['similarity'], reverse=True)
            
            results = []
            for item in similarities[:top_k]:
                chunk = item['chunk']
                knowledge = knowledge_manager.get(db, id=chunk.knowledge_id)
                if knowledge:
                    results.append({
                        'knowledge_id': str(knowledge.id),
                        'file_name': knowledge.file_name,
                        'content': chunk.content,
                        'similarity': item['similarity'],
                        'chunk_index': chunk.chunk_index
                    })
            
            return results
            
        except Exception as e:
            raise Exception(f"异步搜索失败: {str(e)}")
    
    def get_all_knowledge(self, db: Session) -> List[Dict[str, Any]]:
        """获取所有知识信息"""
        knowledge = knowledge_manager.get_all_with_basic_info(db)
        return [
            {
                'id': str(doc.id),
                'file_name': doc.file_name,
                'file_type': doc.file_type,
                'upload_at': doc.uploaded_at.isoformat(),
                'file_size': doc.file_size
            }
            for doc in knowledge
        ]
    
    def get_knowledge_by_type(self, db: Session, file_type: str, skip: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        """根据文件类型获取知识，支持分页并按上传时间升序排列"""
        knowledge = knowledge_manager.get_multi_by_file_type(db, file_type=file_type, skip=skip, limit=limit)
        return [
            {
                'id': str(doc.id),
                'file_name': doc.file_name,
                'file_type': doc.file_type,
                'upload_at': doc.uploaded_at.isoformat(),
                'file_size': doc.file_size
            }
            for doc in knowledge
        ]
    
    def search_knowledge_by_content(self, db: Session, search_term: str, skip: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        """根据内容搜索知识，支持分页并按上传时间升序排列"""
        knowledge = knowledge_manager.search_by_content(db, search_term=search_term, skip=skip, limit=limit)
        return [
            {
                'id': str(doc.id),
                'file_name': doc.file_name,
                'file_type': doc.file_type,
                'upload_at': doc.uploaded_at.isoformat(),
                'file_size': doc.file_size,
                'content_preview': doc.content[:200] + "..." if len(doc.content) > 200 else doc.content
            }
            for doc in knowledge
        ]
    
    def get_knowledge_chunks(self, db: Session, knowledge_id: str, skip: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        """获取知识的所有chunk"""
        try:
            knowledge_id = uuid.UUID(knowledge_id)
            chunks = knowledge_chunk_manager.get_multi_by_knowledge(db, knowledge_id=knowledge_id, skip=skip, limit=limit)
            return [
                {
                    'id': str(chunk.id),
                    'chunk_index': chunk.chunk_index,
                    'content': chunk.content,
                    'created_at': chunk.created_at.isoformat(),
                    'has_embedding': chunk.embedding is not None
                }
                for chunk in chunks
            ]
        except ValueError:
            raise Exception("无效的知识ID格式")
    
    def delete_knowledge(self, knowledge_id: str, db: Session) -> bool:
        """删除知识"""
        try:
            knowledge_id = uuid.UUID(knowledge_id)

            knowledge = knowledge_manager.get(db, id=knowledge_id)
            if knowledge:
                knowledge_manager.remove(db, id=knowledge_id)
                return True
            return False
            
        except ValueError:
            raise Exception("无效的知识ID格式")
        except Exception as e:
            db.rollback()
            raise Exception(f"知识删除失败: {str(e)}")
    
    def get_knowledge_by_id(self, db: Session, knowledge_id: str) -> Optional[Dict[str, Any]]:
        """根据ID获取知识详情"""
        try:
            knowledge_id = uuid.UUID(knowledge_id)
            knowledge = knowledge_manager.get(db, id=knowledge_id)
            if knowledge:
                return {
                    'id': str(knowledge.id),
                    'file_name': knowledge.file_name,
                    'file_type': knowledge.file_type,
                    'file_path': knowledge.file_path,
                    'content': knowledge.content,
                    'upload_at': knowledge.uploaded_at.isoformat(),
                    'file_size': knowledge.file_size
                }
            return None
        except ValueError:
            raise Exception("无效的知识ID格式")
        
knowledge_service = KnowledgeBase()