#sch_review_session.py
from pydantic import BaseModel
from typing import Any, Dict, Optional, List
from datetime import datetime

from app.db.models.review_session import ReviewStatus as ReviewStatusEnum

from .sch_file import RegulationDocumentSchema, DatasetFileSchema # Placeholder, define these next
from .sch_risk import RiskItemSchema # Placeholder
from .sch_conversation import ConversationSchema # Placeholder

class ReviewSessionBase(BaseModel):
    name: str
    review_topic: str
    status: ReviewStatusEnum = ReviewStatusEnum.PENDING
    regulations_summary_for_prompt : Optional[str] = None
    datasets_schema_for_prompt : Optional[str] = None
    supplementary_infos: Optional[str] = None
    audit_plan: Optional[Dict[str, Any]] = None  # 新增审查计划字段
    setting_json: Optional[Dict[str, Any]] = None  # 设置向导内容


class ReviewSessionCreate(ReviewSessionBase):
    pass

class ReviewSessionUpdate(ReviewSessionBase):
    pass

class ReviewSessionInDBBase(ReviewSessionBase):
    id: int
    owner_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    final_report_content: Optional[str] = None
    final_report_path: Optional[str] = None

    class Config:
        from_attributes = True
        use_enum_values = True 

class ReviewSession(ReviewSessionInDBBase):
    pass

class ReviewSessionList(BaseModel): # 自定义返回审查会话列表格式
    code: int
    msg: str
    count: int
    data: List[ReviewSession]

class ReviewSessionDetail(ReviewSessionInDBBase):
    regulation_documents: List['RegulationDocumentSchema'] = []
    dataset_files: List['DatasetFileSchema'] = []
    risk_items: List['RiskItemSchema'] = []
    conversations: List['ConversationSchema'] = [] 

ReviewSessionDetail.model_rebuild()