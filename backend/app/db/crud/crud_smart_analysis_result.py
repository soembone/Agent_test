from typing import List, Optional
from sqlalchemy.orm import Session
from app.db.base_class import CRUDBase
from app.db.models.smart_analysis_result import SmartAnalysisResult
from app.schemas.sch_smart_analysis import SmartAnalysisResultCreate, SmartAnalysisResultBase

class CRUDSmartAnalysisResult(CRUDBase[SmartAnalysisResult, SmartAnalysisResultCreate, SmartAnalysisResultBase]):
    def get_by_session(self, db: Session, *, review_session_id: int, skip: int = 0, limit: int = 100) -> List[SmartAnalysisResult]:
        return (
            db.query(self.model)
            .filter(SmartAnalysisResult.review_session_id == review_session_id)
            .order_by(SmartAnalysisResult.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

smart_analysis_result = CRUDSmartAnalysisResult(SmartAnalysisResult)
