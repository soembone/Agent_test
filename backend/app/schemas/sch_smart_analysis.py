from pydantic import BaseModel
from typing import Any, Dict, List, Optional
from datetime import datetime

class SmartAnalysisRequest(BaseModel):
    review_session_id: int
    query: str

class SmartAnalysisResponse(BaseModel):
    sql_query: str
    data: List[Dict[str, Any]]
    echarts_option: Dict[str, Any]

class SmartAnalysisResultBase(BaseModel):
    query: str
    sql_query: str
    echarts_option: Dict[str, Any]

class SmartAnalysisResultCreate(SmartAnalysisResultBase):
    review_session_id: int

class SmartAnalysisResultResponse(SmartAnalysisResultBase):
    id: int
    review_session_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
