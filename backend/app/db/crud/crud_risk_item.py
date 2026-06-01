from typing import List, Tuple

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.db.base_class import CRUDBase
from app.db.models.risk_item import RiskItem, RiskStatus
from app.schemas.sch_risk import RiskItemCreate, RiskItemStats, RiskItemUpdate


class CRUDRiskItem(CRUDBase[RiskItem, RiskItemCreate, RiskItemUpdate]):
    def create_for_review_session(
        self, db: Session, *, obj_in: RiskItemCreate 
    ) -> RiskItem:
        db_obj = RiskItem(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj
    
    def get_multi_by_review_session(
        self, db: Session, *, review_session_id: int, skip: int = 0, limit: int = 100
    ) -> List[RiskItem]:
        return (
            db.query(self.model)
            .filter(RiskItem.review_session_id == review_session_id)
            .offset(skip)
            .limit(limit)
            .all()
        )
    
    def get_multi_by_review_session_with_count(
        self, db: Session, *, review_session_id: int, skip: int = 0, limit: int = 100
    ) -> Tuple[List[RiskItem], int]:
        """获取指定审查会话的风险点列表及总数"""
        # 获取总数
        total_count = (
            db.query(func.count(self.model.id))
            .filter(RiskItem.review_session_id == review_session_id)
            .scalar()
        )
        
        # 获取分页数据
        items = (
            db.query(self.model)
            .filter(RiskItem.review_session_id == review_session_id)
            .offset(skip)
            .limit(limit)
            .all()
        )
        
        return items, total_count
    
    def get_stats_by_review_session(
        self, db: Session, *, review_session_id: int
    ) -> RiskItemStats:
        """获取指定审查会话的风险点统计信息"""
        # 获取总数和各状态数量
        query = db.query(
            func.count(RiskItem.id).label('total_count'),
            func.sum(case((RiskItem.status == RiskStatus.PENDING, 1), else_=0)).label('pending_count'),
            func.sum(case((RiskItem.status == RiskStatus.VERIFIED, 1), else_=0)).label('verified_count'),
            func.sum(case((RiskItem.status == RiskStatus.REJECTED, 1), else_=0)).label('rejected_count'),
            func.sum(case((RiskItem.status == RiskStatus.ACCEPTED, 1), else_=0)).label('accepted_count'),
            func.sum(case((RiskItem.status == RiskStatus.MANUSCRIPT, 1), else_=0)).label('manuscript_count')
        ).filter(RiskItem.review_session_id == review_session_id)
        
        result = query.first()
        
        # 处理空结果
        total_count = result.total_count or 0
        pending_count = result.pending_count or 0
        verified_count = result.verified_count or 0
        rejected_count = result.rejected_count or 0
        accepted_count = result.accepted_count or 0
        manuscript_count = result.manuscript_count or 0
        
        return RiskItemStats(
            total_count=total_count,
            pending_count=pending_count,
            verified_count=verified_count,
            rejected_count=rejected_count,
            accepted_count=accepted_count,
            manuscript_count=manuscript_count
        )
    

risk_item_manager = CRUDRiskItem(RiskItem)