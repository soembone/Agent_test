#sch_risk.py

import uuid
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import enum

# Re-exporting from models for consistency in API
from app.db.models.risk_item import RiskStatus as RiskStatusEnum

class RiskItemBase(BaseModel):
    title: str
    description: str
    review_session_id: int
    conversation_id: Optional[uuid.UUID] = None
    status: RiskStatusEnum = RiskStatusEnum.PENDING
    # 新增字段
    category: Optional[str] = None
    company: Optional[str] = None
    amount: Optional[str] = None
    is_rectified: Optional[str] = None
    deadline: Optional[str] = None
    rectification_measures: Optional[str] = None

class RiskItemCreate(RiskItemBase):
    pass

class RiskItemUpdate(BaseModel):
    status: Optional[RiskStatusEnum] = None
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    company: Optional[str] = None
    amount: Optional[str] = None
    is_rectified: Optional[str] = None
    deadline: Optional[str] = None
    rectification_measures: Optional[str] = None

class RiskItemSchema(RiskItemBase):
    id: int #数据库自动生成
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
        use_enum_values = True

class RiskItemStats(BaseModel):
    """统计信息"""
    total_count: int  # 总数量
    pending_count: int  # 待处置数量
    verified_count: int  # 人工核查数量
    rejected_count: int  # 忽略数量
    accepted_count: int  # 移交线索数量
    manuscript_count: int  # 形成底稿数量