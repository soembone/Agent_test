import json
from typing import List, Any, Dict, Optional

from sqlalchemy.orm import Session

from app.db.base_class import CRUDBase
from app.db.models.review_session import ReviewSession
from app.schemas.sch_review_session import ReviewSessionCreate, ReviewSessionUpdate
from app.db.crud.crud_dataset_file import dataset_file_manager
from app.db.crud.crud_regulation_document import regulation_document_manager
from app.core.config import get_logger

logger = get_logger(__name__)

class CRUDReviewSession(CRUDBase[ReviewSession, ReviewSessionCreate, ReviewSessionUpdate]):
    def create_with_owner(
        self, db: Session, *, obj_in: ReviewSessionCreate, owner_id: int
    ) -> ReviewSession:
        obj_data = obj_in.model_dump()
        
        db_obj = ReviewSession(**obj_data, owner_id=owner_id)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def get_multi_by_owner(
        self, db: Session, *, owner_id: int, skip: int = 0, limit: int = 100
    ) -> List[ReviewSession]:
        return (
            db.query(self.model)
            .filter(ReviewSession.owner_id == owner_id)
            .offset(skip)
            .limit(limit)
            .all()
        )
        
    def refresh_aggregated_prompts(self, db: Session, db_obj: ReviewSession) -> None:
        """
        根据关联的文档和数据集文件，刷新 ReviewSession 对象的聚合提示字段。
        """
        # 聚合规章制度摘要
        # SQLAlchemy 的关系属性 (db_obj.regulation_documents) 会在访问时加载相关对象
        summaries = [
            doc.content_summary
            for doc in db_obj.regulation_documents
            if doc.content_summary  # 只包括非空的摘要
        ]
        db_obj.regulations_summary_for_prompt = "\n\n<summary_separator>\n\n".join(summaries)

        # 聚合数据集结构
        schemas = [
            ds_file.db_schema
            for ds_file in db_obj.dataset_files
            if ds_file.db_schema  # 只包括非空的 schema
        ]
        db_obj.datasets_schema_for_prompt = "\n\n<schema_separator>\n\n".join(schemas)
        # 提交更改
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)

    def get_audit_plan(self, db: Session, *, review_session_id: int) -> Optional[Dict[str, Any]]:
        """获取指定审查会话的审查计划"""
        session = self.get(db, id=review_session_id)
        if not session:
            raise ValueError(f"审查会话ID={review_session_id}不存在")
        
        return session.audit_plan
    
    def update_audit_plan(self, db: Session, *, review_session_id: int, audit_plan: Dict[str, Any]) -> bool:
        """更新指定审查会话的审查计划"""
        session = self.get(db, id=review_session_id)
        if not session:
            raise ValueError(f"审查会话ID={review_session_id}不存在")
    
        try:
            session.audit_plan = audit_plan
            db.commit()
            db.refresh(session)
            return True
        except Exception as e:
            logger.error(f"更新audit_plan失败：{str(e)}")
            db.rollback()
            raise e

    def get_setting_json(self, db: Session, *, review_session_id: int) -> Optional[Dict[str, Any]]:
        """获取指定审查会话的设置向导内容"""
        session = self.get(db, id=review_session_id)
        if not session:
            raise ValueError(f"审查会话ID={review_session_id}不存在")
        
        return session.setting_json
    
    def update_setting_json(self, db: Session, *, review_session_id: int, setting_json: Dict[str, Any]) -> bool:
        """更新指定审查会话的设置向导内容"""
        session = self.get(db, id=review_session_id)
        if not session:
            raise ValueError(f"审查会话ID={review_session_id}不存在")
        
        try:
            session.setting_json = setting_json
            db.commit()
            db.refresh(session)
            return True
        except Exception as e:
            logger.error(f"更新setting_json失败：{str(e)}")
            db.rollback()
            raise e

    def update(
        self, db: Session, *, db_obj: ReviewSession, obj_in: ReviewSessionUpdate | dict[str, Any]
    ) -> ReviewSession:
        """
        更新 ReviewSession 实例。
        """
        update_data_dict = {}
        if isinstance(obj_in, dict):
            update_data_dict = obj_in
        else:  
            update_data_dict = obj_in.model_dump(exclude_unset=True)

        for field, value in update_data_dict.items():
            # 确保只更新 ReviewSessionUpdate schema 中定义的字段，以及模型中存在的字段
            if hasattr(db_obj, field):
                # SQLAlchemy JSON字段会自动处理dict类型的序列化
                setattr(db_obj, field, value)

        db.add(db_obj) 
        db.commit()
        db.refresh(db_obj) 
        return db_obj
    
    def remove(self, db, *, id):
        # 删除 ReviewSession 实例，同时需要删除关联的文档和数据集文件
        
        # 1. 删除关联的文档
        regulation_documents = db.query(regulation_document_manager.model).filter(
            regulation_document_manager.model.review_session_id == id
        ).all()

        for doc in regulation_documents:
            regulation_document_manager.remove(db, id=doc.id)

        # 2. 删除关联的数据集文件
        dataset_files = db.query(dataset_file_manager.model).filter(
            dataset_file_manager.model.review_session_id == id
        ).all()
        for ds_file in dataset_files:
            dataset_file_manager.remove(db, id=ds_file.id)

        # 3. 删除 ReviewSession 实例
        return super().remove(db, id=id)

review_session_manager = CRUDReviewSession(ReviewSession)