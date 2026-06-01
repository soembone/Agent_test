import os
from typing import List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import create_engine, text # Added import


from app.db.base_class import CRUDBase
from app.db.models.dataset_file import DatasetFile
from app.schemas.sch_file import DatasetFileCreate
from app.core.config import logger, settings

DatasetFileUpdate = BaseModel

class CRUDDatasetFile(CRUDBase[DatasetFile, DatasetFileCreate, DatasetFileUpdate]):
    def create_for_review_session(
        self, db: Session, *, obj_in: DatasetFileCreate, review_session_id: int, file_path: str
    ) -> DatasetFile:
        db_obj = DatasetFile(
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
    ) -> List[DatasetFile]:
        return (
            db.query(self.model)
            .filter(DatasetFile.review_session_id == review_session_id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def remove(self, db: Session, *, id: int) -> Optional[DatasetFile]:
        obj = db.query(self.model).get(id)
        if obj:
            # 1. 删除数据库表
            table_name_in_db = obj.table_name_in_db
            if table_name_in_db:
                try:
                    datasets_db_engine = create_engine(settings.DATABASE_URL_FOR_DATASETS)
                    with datasets_db_engine.connect() as conn:
                        transaction = conn.begin()
                        try:
                            conn.execute(text(f'DROP TABLE IF EXISTS "{table_name_in_db}"'))
                            transaction.commit()
                            logger.info(f"成功从数据集数据库中删除数据集文件 ID {id} 的表 '{table_name_in_db}'。")
                        except Exception as e_table:
                            transaction.rollback()
                            logger.error(f"删除数据集文件 ID {id} 的表 '{table_name_in_db}' 时出错: {e_table}")
                except Exception as e_conn:
                    logger.error(f"连接数据集数据库以删除数据集文件 ID {id} 的表时出错: {e_conn}")

            # 2. 删除物理文件
            file_path = obj.file_path
            if file_path and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"成功删除数据集文件 ID {id} 的物理文件: {file_path}")
                except OSError as e_file:
                    logger.error(f"删除数据集文件 ID {id} 的物理文件 {file_path} 时出错: {e_file}")
            else:
                logger.warning(f"数据集文件 ID {id} 的文件路径 {file_path} 不存在")
            # 3. 删除数据库记录
            db.delete(obj)
            db.commit()
        return obj
dataset_file_manager = CRUDDatasetFile(DatasetFile)