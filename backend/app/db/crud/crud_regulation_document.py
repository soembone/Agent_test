import os
from typing import List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.base_class import CRUDBase
from app.db.models.regulation_document import RegulationDocument
from app.schemas.sch_file import RegulationDocumentCreate
from app.core.config import logger 

RegulationDocumentUpdate = BaseModel

class CRUDRegulationDocument(CRUDBase[RegulationDocument, RegulationDocumentCreate, RegulationDocumentUpdate]):
    def create_for_review_session(
        self, db: Session, *, obj_in: RegulationDocumentCreate, review_session_id: int, file_path: str
    ) -> RegulationDocument:
        db_obj = RegulationDocument(
            **obj_in.model_dump(), 
            review_session_id=review_session_id,
            file_path=file_path
        )
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def get_multi_by_review_session(
        self, db: Session, *, review_session_id: int, skip: int = 0, limit: int = 100
    ) -> List[RegulationDocument]:
        return (
            db.query(self.model)
            .filter(RegulationDocument.review_session_id == review_session_id)
            .offset(skip)
            .limit(limit)
            .all()
        )
    
    def remove(self, db: Session, *, id: int) -> Optional[RegulationDocument]:  
        obj = db.query(self.model).get(id)
        if obj:
            file_path = obj.file_path
            # 删除物理文件
            if file_path and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"成功删除制度文档 ID {id} 的物理文件: {file_path}")
                except OSError as e:
                    logger.error(f"删除制度文档 ID {id} 的物理文件 {file_path} 时出错: {e}")
            else:
                logger.warning(f"制度文档 ID {id} 的文件路径 {file_path} 不存在")        
            db.delete(obj)
            db.commit()
        return obj


regulation_document_manager = CRUDRegulationDocument(RegulationDocument)