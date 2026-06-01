import html
import os
import uuid
from typing import List, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db import crud
from app.schemas.sch_file import DatasetFileCreate, DatasetFileSchema, FileUploadResponse, RegulationDocumentCreate, RegulationDocumentSchema
from app.schemas.sch_base_response import BaseResponse
from app.schemas.sch_user import User
from app.api.v1 import deps
from app.db.db_session import get_db, get_db_context
from app.core.config import settings, get_logger
from app.services.file_service import file_service
from app.db.models.review_session import ReviewSession

# 任务状态管理
from enum import Enum
from typing import Dict

class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing" 
    COMPLETED = "completed"
    FAILED = "failed"

# 简易内存任务状态存储
task_status_store: Dict[str, Dict] = {}

# 预览行数限制配置
DATASET_PREVIEW_ROW_LIMIT = 500

logger = get_logger(__name__)
router = APIRouter()

def verify_session_ownership(db: Session, session_id: int, current_user: User) -> ReviewSession:
    """验证用户是否有权操作此会话相关的文件"""
    session = crud.review_session_manager.get(db, id=session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"未找到审查会话 {session_id}")
    if session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="当前用户无权访问此审查会话")
    return session

def background_process_regulation_document(
    file_id: int,
    review_session_id: int,
    file_location: str,
    review_topic: str,
    task_id: str
):
    """后台处理规章文档摘要提取"""
    try:
        task_status_store[task_id]["status"] = TaskStatus.PROCESSING
        task_status_store[task_id]["updated_at"] = datetime.now()
        
        with get_db_context() as db:
            db_file = crud.regulation_document_manager.get(db, id=file_id)
            if not db_file:
                raise ValueError(f"未找到文档记录 ID: {file_id}")
            
            if review_topic:
                logger.info(f"开始为文档 {file_id} 提取摘要，主题：{review_topic}")
                db_file = file_service.extract_and_save_regulation_summary(
                    db=db,
                    regulation_document_record=db_file,
                    review_topic=review_topic
                )
                
                # 更新审查会话的聚合提示
                review_session = crud.review_session_manager.get(db, id=review_session_id)
                crud.review_session_manager.refresh_aggregated_prompts(db, db_obj=review_session)
            
            task_status_store[task_id]["status"] = TaskStatus.COMPLETED
            task_status_store[task_id]["result"] = {
                "file_id": file_id,
                "content_summary": db_file.content_summary if db_file else None
            }
            task_status_store[task_id]["updated_at"] = datetime.now()
            logger.info(f"文档 {file_id} 摘要提取完成")
    except Exception as e:
        logger.error(f"后台处理文档 {file_id} 失败: {e}")
        task_status_store[task_id]["status"] = TaskStatus.FAILED
        task_status_store[task_id]["error"] = str(e)
        task_status_store[task_id]["updated_at"] = datetime.now()
        
        # 清理失败的文件
        file_service.cleanup_file(file_location)

def background_process_dataset_file(
    file_id: int,
    review_session_id: int,
    file_location: str,
    task_id: str
):
    """后台处理数据集文件"""
    try:
        task_status_store[task_id]["status"] = TaskStatus.PROCESSING
        task_status_store[task_id]["updated_at"] = datetime.now()
        
        with get_db_context() as db:
            db_file_record = crud.dataset_file_manager.get(db, id=file_id)
            if not db_file_record:
                raise ValueError(f"未找到数据集记录 ID: {file_id}")
            
            logger.info(f"开始处理数据集文件 {file_id}")
            updated_db_file_record = file_service.process_dataset_excel_and_ingest_to_db(
                db=db,
                dataset_file_record=db_file_record,
                excel_file_path=file_location,
                use_original_header_for_columns=True
            )
            
            # 更新审查会话的聚合提示
            review_session = crud.review_session_manager.get(db, id=review_session_id)
            crud.review_session_manager.refresh_aggregated_prompts(db, db_obj=review_session)
            
            task_status_store[task_id]["status"] = TaskStatus.COMPLETED
            task_status_store[task_id]["result"] = {
                "file_id": updated_db_file_record.id,
                "table_name_in_db": updated_db_file_record.table_name_in_db,
                "db_schema": updated_db_file_record.db_schema
            }
            task_status_store[task_id]["updated_at"] = datetime.now()
            logger.info(f"数据集文件 {file_id} 处理完成")
            
    except Exception as e:
        logger.error(f"后台处理数据集 {file_id} 失败: {e}")
        task_status_store[task_id]["status"] = TaskStatus.FAILED
        task_status_store[task_id]["error"] = str(e)
        task_status_store[task_id]["updated_at"] = datetime.now()
        
        # 清理失败的文件
        file_service.cleanup_file(file_location)

@router.post(
    "/regulations", 
    response_model=BaseResponse[FileUploadResponse]
)
async def upload_regulation_document(
    background_tasks: BackgroundTasks,
    review_session_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    上传规章制度文档到指定的审查会话。
        请求头：
            Content-Type: multipart/form-data
            Authorization: Bearer <access_token>
        表单参数：
            review_session_id: int - 审查会话ID
        请求体：
            file: UploadFile - 规章制度文档文件(.docx/.doc)
        响应体：{
            "code": 0,
            "msg": "规章制度文档上传成功，正在后台处理",
            "data": {
                "filename": "string",
                "content_type": "string",
                "file_id": 1,
                "file_path": "string",
                "task_id": "string"
            }
        }
    """
    review_session = verify_session_ownership(db, review_session_id, current_user) 
    
    file.file.seek(0, os.SEEK_END)
    file_size = file.file.tell()
    file.file.seek(0)

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="上传的文件不能为空。"
        )

    # 使用文件服务保存文件
    try:
        file_location = file_service.save_uploaded_file(file, settings.REGULATIONS_DIR, file.filename)
    except Exception as e:
        logger.error(f"保存文件 {file.filename} 时出错: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"保存文件失败: {e}")

    db_file = None
    try:
        file_schema_in = RegulationDocumentCreate(
            file_name=file.filename,
            file_type=file.content_type or "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        db_file = crud.regulation_document_manager.create_for_review_session(
            db=db,
            obj_in=file_schema_in,
            review_session_id=review_session_id,
            file_path=file_location
        )

        # 生成任务ID并启动后台任务
        task_id = f"regulation_{db_file.id}_{uuid.uuid4().hex[:8]}"
        task_status_store[task_id] = {
            "status": TaskStatus.PENDING,
            "file_id": db_file.id,
            "file_name": file.filename,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }

        # 启动后台摘要提取任务
        if review_session.review_topic:
            background_tasks.add_task(
                background_process_regulation_document,
                db_file.id,
                review_session_id,
                file_location,
                review_session.review_topic,
                task_id
            )
            logger.info(f"规章文档 {db_file.id} 上传成功，后台摘要提取已启动，任务ID: {task_id}")
        else:
            task_status_store[task_id]["status"] = TaskStatus.COMPLETED
            task_status_store[task_id]["result"] = {"file_id": db_file.id, "content_summary": None}
            logger.info(f"规章文档 {db_file.id} 上传成功，无审查主题，跳过摘要提取")

        response_data = FileUploadResponse(
            filename=file.filename,
            content_type=file.content_type,
            file_id=db_file.id,
            file_path=file_location,
            task_id=task_id,
        )
        
        return BaseResponse(code=0, msg="规章制度文档上传成功，正在后台处理", data=response_data)
        
    except Exception as e:
        logger.error(f"会话 {review_session_id} 的制度文档数据库操作期间出错: {e}")
        
        file_service.cleanup_file(file_location)
        
        if db_file and db_file.id:
            try:
                crud.regulation_document_manager.remove(db=db, id=db_file.id)
                db.commit()
            except Exception:
                db.rollback()
        else:
            db.rollback()

        if isinstance(e, HTTPException):
            raise
        else:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"处理文件时出错: {str(e)}")

@router.post(
    "/datasets", 
    response_model=BaseResponse[FileUploadResponse]
)
async def upload_dataset_file(
    background_tasks: BackgroundTasks,
    review_session_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    上传数据集文件到指定的审查会话。
        请求头：
            Content-Type: multipart/form-data
            Authorization: Bearer <access_token>
        表单参数：
            review_session_id: int - 审查会话ID
        请求体：
            file: UploadFile - 数据集文件(.xlsx/.xls/.csv)
        响应体：{
            "code": 0,
            "msg": "数据集文件上传成功，正在后台处理",
            "data": {
                "filename": "string",
                "content_type": "string",
                "file_id": 1,
                "file_path": "string",
                "task_id": "string"
            }
        }
    """
    verify_session_ownership(db, review_session_id, current_user)

    # 使用文件服务保存文件
    try:
        file_location = file_service.save_uploaded_file(file, settings.DATASETS_DIR, file.filename)
    except Exception as e:
        logger.error(f"保存数据集文件 {file.filename} 时出错: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"无法保存文件: {e}")
    
    db_file_record = None
    try:    
        file_schema_in = DatasetFileCreate(
            file_name=file.filename, 
            file_type=file.content_type or "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" 
        )
        db_file_record = crud.dataset_file_manager.create_for_review_session(
            db=db,
            obj_in=file_schema_in,
            review_session_id=review_session_id,
            file_path=file_location 
        )

        # 生成任务ID并启动后台任务
        task_id = f"dataset_{db_file_record.id}_{uuid.uuid4().hex[:8]}"
        task_status_store[task_id] = {
            "status": TaskStatus.PENDING,
            "file_id": db_file_record.id,
            "file_name": file.filename,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }

        # 启动后台数据处理任务
        background_tasks.add_task(
            background_process_dataset_file,
            db_file_record.id,
            review_session_id,
            file_location,
            task_id
        )
        
        logger.info(f"数据集文件 {db_file_record.id} 上传成功，后台处理已启动，任务ID: {task_id}")

        response_data = FileUploadResponse(
            filename=file.filename,
            content_type=file.content_type,
            file_id=db_file_record.id,
            file_path=file_location,
            task_id=task_id,
        )

        return BaseResponse(code=0, msg="数据集文件上传成功，正在后台处理", data=response_data)
        
    except Exception as e:
        logger.error(f"为会话 {review_session_id} 处理数据集 {file.filename} 时出错: {e}")
        
        file_service.cleanup_file(file_location)
        
        if db_file_record and db_file_record.id:
             try:
                 crud.dataset_file_manager.remove(db, id=db_file_record.id)
                 db.commit() 
             except Exception:
                 db.rollback()
        else:
            db.rollback()

        if isinstance(e, ValueError):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
        elif isinstance(e, HTTPException):
            raise
        else:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"处理文件时出错: {str(e)}")

@router.get("/tasks/{task_id}/status", response_model=BaseResponse[dict])
async def get_task_status(
    task_id: str,
    current_user: User = Depends(deps.get_current_active_user)
) -> Any:
    """
    查询后台任务状态
    任务状态说明：
    - pending: 任务已创建，等待开始处理
    - processing: 任务正在执行中
    - completed: 任务已成功完成
    - failed: 任务执行失败
        请求头：
            Authorization: Bearer <access_token>
        路径参数：
            task_id: str - 任务唯一标识符（文件上传时返回）
        请求体：无
        响应体：{
            "code": 0,
            "msg": "获取任务状态成功",
            "data": {
                "status": "processing",                    // 任务状态
                "file_id": 123,                           // 关联文件ID
                "file_name": "规章制度.docx",              // 文件名
                "created_at": "2025-05-25T10:00:00",      // 任务创建时间
                "updated_at": "2025-05-25T10:05:00",      // 最后更新时间
                "result": {                               // 成功时的结果（仅completed状态）
                    "file_id": 123,
                    "content_summary": "...",             // 规章文档摘要（仅规章文档）
                    "table_name_in_db": "dataset_123",   // 数据表名（仅数据集）
                    "db_schema": {...}                    // 数据库结构（仅数据集）
                },
                "error": "错误信息"                        // 失败时的错误信息（仅failed状态）
            }
        }
    """
    if task_id not in task_status_store:
        raise HTTPException(status_code=404, detail="未找到指定的任务")
    
    task_info = task_status_store[task_id].copy()
    
    # 清理过期任务
    now = datetime.now()
    if (now - task_info["updated_at"]).total_seconds() > 3600:  # 1小时后清理
        if task_info["status"] in [TaskStatus.COMPLETED, TaskStatus.FAILED]:
            del task_status_store[task_id]
    
    return BaseResponse(code=0, msg="获取任务状态成功", data=task_info)

@router.get("/preview/datasets/{file_id}", response_model=BaseResponse[str])
async def preview_dataset_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
) -> Any:
    """
    预览指定数据文件。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            file_id: int - 数据文件ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "获取预览成功",
            "data": "<HTML格式的表格预览内容>"
        }
    """
    db_file = crud.dataset_file_manager.get(db, id=file_id)
    if not db_file:
        error_html = f"<div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'><p style='margin:0;'>未找到数据文件记录 (ID: {file_id})</p></div>"
        return BaseResponse(code=1, msg="未找到数据文件记录", data=error_html)

    try:
        verify_session_ownership(db, db_file.review_session_id, current_user)
    except HTTPException as e:
        error_html = f"<div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'><p style='margin:0;'>权限错误: {html.escape(e.detail)}</p></div>"
        return BaseResponse(code=1, msg="权限错误", data=error_html)

    if not db_file.file_path or not os.path.exists(db_file.file_path):
        error_html = f"<div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'><p style='margin:0;'>未找到服务器文件: {html.escape(db_file.file_name)}</p></div>"
        return BaseResponse(code=1, msg="未找到服务器文件", data=error_html)

    # 使用文件服务进行预览
    success, message, content_html = file_service.preview_dataset_file(
        db_file.file_path, 
        db_file.file_name, 
        DATASET_PREVIEW_ROW_LIMIT
    )
    
    return BaseResponse(code=0 if success else 1, msg=message, data=content_html)

@router.get("/preview/regulations/{file_id}", response_model=BaseResponse[str])
async def preview_regulation_document(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
) -> Any:
    """
    预览指定规章制度文件。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            file_id: int - 规章文档ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "获取预览成功",
            "data": "<HTML格式的文档预览内容>"
        }
    """
    db_file = crud.regulation_document_manager.get(db, id=file_id)
    if not db_file:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>文档未找到</h4>
            <p style='margin: 0;'>未找到规章文档记录 (ID: {file_id})</p>
        </div>
        """
        return BaseResponse(code=1, msg="未找到规章文档记录", data=error_html)

    try:
        verify_session_ownership(db, db_file.review_session_id, current_user)
    except HTTPException as e:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>权限错误</h4>
            <p style='margin: 0;'>{html.escape(e.detail)}</p>
        </div>
        """
        return BaseResponse(code=1, msg="权限错误", data=error_html)

    if not db_file.file_path or not os.path.exists(db_file.file_path):
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>文件未找到</h4>
            <p style='margin: 0;'>服务器上未找到文件: <strong>{html.escape(db_file.file_name)}</strong> (ID: {file_id})</p>
        </div>
        """
        return BaseResponse(code=1, msg="服务器上未找到文件", data=error_html)

    # 使用文件服务进行预览
    success, message, content_html = file_service.preview_regulation_document(
        db_file.file_path, 
        db_file.file_name
    )

    # 使用优化的HTML格式包装预览内容
    preview_html = f"""
    <div class='regulation-preview' style='font-family: Arial, sans-serif; line-height: 1.6; color: #333;'>
        <div class='preview-header' style='background-color: #e7f3ff; padding: 15px; border-radius: 6px 6px 0 0; border-bottom: 2px solid #007bff;'>
            <h3 style='margin: 0; color: #007bff; font-size: 1.2em;'>
                规章制度文档预览
            </h3>
            <p style='margin: 5px 0 0 0; color: #6c757d; font-size: 0.9em;'>
                文档名称：<strong>{html.escape(db_file.file_name)}</strong>
                <br>文件类型：{html.escape(db_file.file_type)}
                <br>上传时间：{db_file.uploaded_at.strftime('%Y-%m-%d %H:%M:%S') if db_file.uploaded_at else '未知'}
            </p>
        </div>
        
        <div class='preview-content' style='background-color: #ffffff; padding: 20px; border: 1px solid #dee2e6; border-top: none; max-height: 600px; overflow-y: auto;'>
            {content_html}
        </div>
        
        <div class='preview-footer' style='background-color: #f8f9fa; padding: 10px 15px; border-radius: 0 0 6px 6px; border-top: 1px solid #dee2e6; margin-top: -1px;'>
            <small style='color: #6c757d; font-size: 0.8em;'>
                文档预览仅显示部分内容。
            </small>
        </div>
    </div>
    """
    
    return BaseResponse(code=0 if success else 1, msg=message, data=preview_html)

@router.get(
    "/regulations", 
    response_model=BaseResponse[List[RegulationDocumentSchema]]
)
def list_regulation_documents_for_session(
    review_session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
    skip: int = 0,
    limit: int = 100
) -> Any:
    """
    列出指定审查会话的所有规章制度文档。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            review_session_id: int - 审查会话ID
            skip: int - 跳过的记录数量（可选，默认0）
            limit: int - 返回的记录数量限制（可选，默认100）
        请求体：无
        响应体：{
            "code": 0,
            "msg": "获取规章制度文档列表成功",
            "data": [
                {
                    "id": 1,
                    "file_name": "string",
                    "file_path": "string",
                    "file_type": "string",
                    "uploaded_at": "2025-05-25T10:00:00",
                    "review_session_id": 1,
                    "content_summary": "string"
                }
            ]
        }
    """
    verify_session_ownership(db, review_session_id, current_user)
    documents = crud.regulation_document_manager.get_multi_by_review_session(
        db, review_session_id=review_session_id, skip=skip, limit=limit
    )
    return BaseResponse(code=0, msg="获取规章制度文档列表成功", data=documents)

@router.get(
    "/datasets", 
    response_model=BaseResponse[List[DatasetFileSchema]]
)
def list_dataset_files_for_session(
    review_session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
    skip: int = 0,
    limit: int = 100
) -> Any:
    """
    列出指定审查会话的所有数据集文件。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            review_session_id: int - 审查会话ID
            skip: int - 跳过的记录数量（可选，默认0）
            limit: int - 返回的记录数量限制（可选，默认100）
        请求体：无
        响应体：{
            "code": 0,
            "msg": "获取数据集文件列表成功",
            "data": [
                {
                    "id": 1,
                    "file_name": "string",
                    "file_path": "string",
                    "file_type": "string",
                    "uploaded_at": "2025-05-25T10:00:00",
                    "review_session_id": 1,
                    "table_metadata": [],
                    "table_name_in_db": "string",
                    "db_schema": "string"
                }
            ]
        }
    """
    verify_session_ownership(db, review_session_id, current_user)
    datasets = crud.dataset_file_manager.get_multi_by_review_session(
        db, review_session_id=review_session_id, skip=skip, limit=limit
    )
    return BaseResponse(code=0, msg="获取数据集文件列表成功", data=datasets)

@router.get("/download/regulations/{file_id}", response_class=FileResponse)
async def download_regulation_document(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
):
    """
    下载规章制度文档。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            file_id: int - 规章文档ID
        请求体：无
        响应体：文件下载流（Content-Type根据文件类型动态设置）
    """
    db_file = crud.regulation_document_manager.get(db, id=file_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="未找到文档")
    
    verify_session_ownership(db, db_file.review_session_id, current_user)

    if not os.path.exists(db_file.file_path):
        raise HTTPException(status_code=404, detail="未找到文档")
        
    return FileResponse(path=db_file.file_path, filename=db_file.file_name, media_type=db_file.file_type)

@router.get("/download/datasets/{file_id}", response_class=FileResponse)
async def download_dataset_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
):
    """
    下载数据集文件。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            file_id: int - 数据文件ID
        请求体：无
        响应体：文件下载流（Content-Type根据文件类型动态设置）
    """
    db_file = crud.dataset_file_manager.get(db, id=file_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="未找到数据文件")

    verify_session_ownership(db, db_file.review_session_id, current_user)

    if not os.path.exists(db_file.file_path):
        raise HTTPException(status_code=404, detail="未找到数据文件")
        
    return FileResponse(path=db_file.file_path, filename=db_file.file_name, media_type=db_file.file_type)

@router.delete("/regulations/{file_id}", response_model=BaseResponse[dict]) 
def delete_regulation_document(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    删除规章制度文档（记录和物理文件）。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            file_id: int - 规章文档ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "规章制度文档删除成功",
            "data": {
                "deleted_id": 1
            }
        }
    """
    db_file = crud.regulation_document_manager.get(db, id=file_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="未找到文档")

    verify_session_ownership(db, db_file.review_session_id, current_user)

    crud.regulation_document_manager.remove(db, id=file_id)

    review_session = crud.review_session_manager.get(db, id=db_file.review_session_id)
    crud.review_session_manager.refresh_aggregated_prompts(db, db_obj=review_session)
    return BaseResponse(code=0, msg="规章制度文档删除成功", data={"deleted_id": file_id})

@router.delete("/datasets/{file_id}", response_model=BaseResponse[dict]) 
def delete_dataset_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    删除数据集文件（记录、物理文件以及在数据集数据库中的对应表格）。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            file_id: int - 数据文件ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "待审数据文件删除成功",
            "data": {
                "file_id": 1
            }
        }
    """
    db_file = crud.dataset_file_manager.get(db, id=file_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="未找到数据文件")

    verify_session_ownership(db, db_file.review_session_id, current_user)

    crud.dataset_file_manager.remove(db, id=file_id)

    review_session = crud.review_session_manager.get(db, id=db_file.review_session_id)
    crud.review_session_manager.refresh_aggregated_prompts(db, db_obj=review_session)
    
    return BaseResponse(code=0, msg="待审数据文件删除成功", data={"file_id": file_id})

@router.get("/summary/regulations/{file_id}", response_model=BaseResponse[str])
async def get_regulation_document_summary(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
) -> Any:
    """
    获取指定规章制度文档的AI提取摘要结果，以HTML格式返回。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            file_id: int - 规章文档ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "获取规章制度文档摘要成功",
            "data": "<HTML格式的摘要内容>"
        }
    """
    db_file = crud.regulation_document_manager.get(db, id=file_id)
    if not db_file:
        error_html = f"""
        <div class='summary-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>文档未找到</h4>
            <p style='margin: 0;'>未找到规章文档记录 (ID: {file_id})</p>
        </div>
        """
        return BaseResponse(code=1, msg="未找到规章文档记录", data=error_html)

    try:
        verify_session_ownership(db, db_file.review_session_id, current_user)
    except HTTPException as e:
        error_html = f"""
        <div class='summary-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>权限错误</h4>
            <p style='margin: 0;'>{html.escape(e.detail)}</p>
        </div>
        """
        return BaseResponse(code=1, msg="权限错误", data=error_html)

    # 检查文档是否有摘要内容
    if not db_file.content_summary or db_file.content_summary.strip() == "":
        empty_html = f"""
        <div class='summary-empty' style='padding: 20px; background-color: #fff3cd; color: #856404; border: 1px solid #ffeaa7; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #856404;'>暂无摘要内容</h4>
            <p style='margin: 0 0 10px 0;'>文档 <strong>{html.escape(db_file.file_name)}</strong> 尚未生成AI摘要。</p>
            <p style='margin: 0; font-size: 0.9em; color: #6c757d;'>
                可能原因：
                <br>• 文档正在后台处理中
                <br>• 审查会话未设置审查主题
                <br>• AI提取过程出现错误
            </p>
        </div>
        """
        return BaseResponse(code=0, msg="文档暂无摘要内容", data=empty_html)

    # 构建摘要HTML内容
    summary_html = f"""
    <div class='regulation-summary' style='font-family: Arial, sans-serif; line-height: 1.6; color: #333;'>
        <div class='summary-header' style='background-color: #e7f3ff; padding: 15px; border-radius: 6px 6px 0 0; border-bottom: 2px solid #007bff;'>
            <h3 style='margin: 0; color: #007bff; font-size: 1.2em;'>
                规章制度文档摘要
            </h3>
            <p style='margin: 5px 0 0 0; color: #6c757d; font-size: 0.9em;'>
                文档名称：<strong>{html.escape(db_file.file_name)}</strong>
                <br>生成时间：{db_file.uploaded_at.strftime('%Y-%m-%d %H:%M:%S') if db_file.uploaded_at else '未知'}
            </p>
        </div>
        
        <div class='summary-content' style='background-color: #ffffff; padding: 20px; border: 1px solid #dee2e6; border-top: none; border-radius: 0 0 6px 6px;'>
            <div style='white-space: pre-wrap; word-wrap: break-word;'>
                {html.escape(db_file.content_summary).replace(chr(10), '<br>')}
            </div>
        </div>
        
        <div class='summary-footer' style='background-color: #f8f9fa; padding: 10px 15px; border-radius: 0 0 6px 6px; border-top: 1px solid #dee2e6; margin-top: -1px;'>
            <small style='color: #6c757d; font-size: 0.8em;'>
                此摘要由规章制度提取AI根据审查主题自动生成，将作为后续审查依据。
            </small>
        </div>
    </div>
    """

    return BaseResponse(code=0, msg="获取规章制度文档摘要成功", data=summary_html)