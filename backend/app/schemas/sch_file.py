#sch_file.py
from typing import Any, List, Optional, Dict 
from pydantic import BaseModel
from datetime import datetime
import json 

# Base file properties
class FileUploadResponse(BaseModel):
    filename: str
    content_type: Optional[str] = None
    file_id: Optional[int] = None # 在数据库中存储的文件ID
    file_path: Optional[str] = None # 文件在服务器上的存储路径
    task_id: Optional[str] = None  # 后台任务ID

class FileRecord(BaseModel): # 
    id: int
    file_name: str
    file_path: str
    file_type: Optional[str] = None
    uploaded_at: datetime
    review_session_id: int

    class Config:
        from_attributes = True

# --- Regulation Document Schemas ---
class RegulationDocumentBase(BaseModel):
    file_name: str
    file_type: Optional[str] = "word"
    content_summary: Optional[str] = None

class RegulationDocumentCreate(RegulationDocumentBase):
    pass  

class RegulationDocumentSchema(FileRecord, RegulationDocumentBase):
    content_summary: Optional[str] = None 
    

# --- Dataset File Schemas ---
class DatasetTableBase(BaseModel):
    original_sheet_name: Optional[str] = None
    db_table_name: str
    db_schema: Optional[Any] = None 

class DatasetTableCreate(DatasetTableBase):
    pass

class DatasetTableSchema(DatasetTableBase):
    id: int
    dataset_file_id: int

    class Config:
        from_attributes = True


class DatasetFileBase(BaseModel):
    file_name: str
    file_type: Optional[str] = "excel"

class DatasetFileCreate(DatasetFileBase):
    pass

class DatasetFileSchema(FileRecord, DatasetFileBase):
    table_metadata: List[DatasetTableSchema] = [] 
    table_name_in_db: Optional[str] = None
    db_schema: Optional[str] = None 

    class Config:
        from_attributes = True