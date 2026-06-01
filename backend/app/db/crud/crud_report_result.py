from typing import List
from sqlalchemy.orm import Session
from app.db.base_class import CRUDBase
from app.db.models.report_result import ReportResult
from app.schemas.sch_report import ReportResultCreate, ReportResultUpdate

class CRUDReportResult(CRUDBase[ReportResult, ReportResultCreate, ReportResultUpdate]):
    def get_by_session(self, db: Session, *, review_session_id: int, skip: int = 0, limit: int = 100) -> List[ReportResult]:
        return (
            db.query(self.model)
            .filter(ReportResult.review_session_id == review_session_id)
            .order_by(ReportResult.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

report_result_manager = CRUDReportResult(ReportResult)
