from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel

class ReportSectionBase(BaseModel):
    title: str
    content: str
class ReportSectionCreate(ReportSectionBase):
    subsections: Optional[List['ReportSectionCreate']] = []
class ReportSection(ReportSectionBase):
    subsections: List['ReportSection'] = []

    class Config:
        from_attributes = True
class SupervisionReportBase(BaseModel):
    title: str
    date: str
class SupervisionReportCreate(SupervisionReportBase):
    setting_guide_id: Optional[str] = None
    review_session_id: int
    additional_context: Optional[str] = ""
class SupervisionReport(SupervisionReportBase):
    basic_situation: ReportSection
    main_problems: ReportSection
    problem_handling: ReportSection
    suggestions: ReportSection
    class Config:
        from_attributes = True
class ReportGenerationRequest(BaseModel):
    review_session_id: int
    additional_context: Optional[str] = ""
class ReportData(BaseModel):
    """报告生成响应的数据部分"""
    report: SupervisionReport
    markdown_content: str
    class Config:
        from_attributes = True
class SummaryReportRequest(BaseModel):
    review_session_ids: List[int]
    title: Optional[str] = "综合监督工作报告"
class SummaryReportData(BaseModel):
    """汇总报告响应的数据部分"""
    content: str
    class Config:
        from_attributes = True
class ReportTemplateData(BaseModel):
    """报告模板响应的数据部分"""
    title: str
    sections: List[Dict[str, str]]
    data_sources: List[str]

    class Config:
        from_attributes = True

# 更新前向引用
ReportSectionCreate.model_rebuild()
ReportSection.model_rebuild()

class ReportResultBase(BaseModel):
    query: str
    title: Optional[str] = None
    markdown_content: str
    report_data: Dict[str, Any]

class ReportResultCreate(ReportResultBase):
    review_session_id: int

class ReportResultResponse(ReportResultBase):
    id: int
    review_session_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ReportResultUpdate(BaseModel):
    query: Optional[str] = None
    title: Optional[str] = None
    markdown_content: Optional[str] = None
    report_data: Optional[Dict[str, Any]] = None