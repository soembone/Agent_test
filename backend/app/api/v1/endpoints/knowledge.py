import asyncio
import re
from typing import List, Any, Optional
import uuid
import os
import shutil
from datetime import datetime

import html
from fastapi.responses import FileResponse
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Query
from sqlalchemy.orm import Session

from app.db.crud import knowledge_chunk_manager, knowledge_manager
from app.schemas.sch_base_response import BaseResponse
from app.schemas.sch_knowledge import KnowledgeListResponse
from app.schemas.sch_user import User
from app.api.v1 import deps
from app.db.db_session import get_db
from app.services.knowledge_service import knowledge_service
from app.services.knowledge_processor import KnowledgeProcessor
from app.services.file_service import file_service 
from app.core.config import settings, get_logger
logger = get_logger(__name__)

router = APIRouter()

# 允许的文件类型
ALLOWED_FILE_TYPES = {
    'pdf': 'application/pdf',
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'doc': 'application/msword',
    'txt': 'text/plain',
    'md': 'text/markdown',
    'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'xls': 'application/vnd.ms-excel'
}

def verify_file_type(file: UploadFile) -> str:
    """验证文件类型并返回文件扩展名"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")
    
    file_extension = file.filename.lower().split('.')[-1]
    if file_extension not in ALLOWED_FILE_TYPES:
        raise HTTPException(
            status_code=400, 
            detail=f"不支持的文件类型: {file_extension}。支持的类型: {', '.join(ALLOWED_FILE_TYPES.keys())}"
        )
    
    return file_extension
def generate_unique_filename(original_filename: str) -> str:
        """根据原始文件名生成一个磁盘上唯一的安全文件名"""
        filename_stem, filename_ext = os.path.splitext(original_filename)
        safe_filename_stem = re.sub(r'[^\w\.-]', '_', filename_stem)
        unique_suffix = uuid.uuid4().hex
        if filename_ext and not filename_ext.startswith('.'):
            filename_ext = '.' + filename_ext
        return f"{safe_filename_stem}_{unique_suffix}{filename_ext}"

async def save_uploaded_file(file: UploadFile, upload_dir: str, file_type: str) -> str:
    """保存上传的文件并返回文件路径，对于doc文件会转换为docx格式"""
    # 确保上传目录存在
    os.makedirs(upload_dir, exist_ok=True)
    
    # 生成唯一文件名
    unique_filename = generate_unique_filename(file.filename)
    file_path = os.path.join(upload_dir, unique_filename)
    
    try:
        # 先保存原始文件
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # 如果是doc文件，需要转换为docx格式
        if file_type.lower() == 'doc':
            processor = KnowledgeProcessor()
            
            try:
                # 转换doc到docx
                docx_path = processor.convert_doc_to_docx(file_path, upload_dir)
                
                # 删除原始doc文件
                if os.path.exists(file_path):
                    os.remove(file_path)
                    logger.info(f"已删除原始doc文件: {file_path}")
                
                # 返回转换后的docx文件路径
                return docx_path
                
            except Exception as e:
                # 转换失败，删除临时文件
                if os.path.exists(file_path):
                    os.remove(file_path)
                raise HTTPException(status_code=500, detail=f"DOC文件转换失败: {str(e)}")
        
        return file_path
        
    except Exception as e:
        # 如果保存失败，删除已创建的文件
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=f"文件保存失败: {str(e)}")

async def process_single_file_upload(
    file: UploadFile, 
    db: Session, 
    uploaded_file_paths: List[str]
) -> dict:
    """处理单个文件的上传"""
    try:
        # 重置文件指针到开始位置
        await file.seek(0)
        
        # 验证文件类型
        file_type = verify_file_type(file)
        
        # 检查文件是否已存在
        existing_doc = knowledge_manager.get_by_file_name(db, file_name=file.filename)
        if existing_doc:
            return {
                'success': False,
                'error': f"文件 {file.filename} 已存在"
            }
        
        # 保存文件（doc文件会自动转换为docx）
        file_path = await save_uploaded_file(file, settings.KNOWLEDGE_DIR, file_type)
        uploaded_file_paths.append(file_path)
        
        # 确定最终的文件名和类型
        final_filename = file.filename
        final_file_type = file_type
        
        # 如果原文件是doc，更新文件名和类型为docx
        if file_type.lower() == 'doc':
            # 获取转换后的文件名
            final_filename = os.path.splitext(file.filename)[0] + '.docx'
            final_file_type = 'docx'
            logger.info(f"DOC文件已转换: {file.filename} -> {final_filename}")
        
        # 添加到知识库
        knowledge_id = await knowledge_service.add_knowledge_async(
            file_path=file_path,
            filename=final_filename,  # 使用转换后的文件名
            file_type=final_file_type,  # 使用转换后的文件类型
            db=db
        )
        
        # 获取文件大小
        file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        
        return {
            'success': True,
            'data': {
                'file_name': final_filename,
                'knowledge_id': knowledge_id,
                'file_type': final_file_type,
                'file_size': file_size,
                'original_filename': file.filename,  # 保留原始文件名信息
                'converted': file_type.lower() == 'doc'  # 标记是否进行了转换
            }
        }
        
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

async def cleanup_uploaded_files(file_paths: List[str]):
    """清理已上传的文件"""
    for file_path in file_paths:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"清理文件: {file_path}")
        except Exception as e:
            logger.warning(f"清理文件失败: {file_path}, 错误: {str(e)}")

@router.post(
    "/",
    response_model=BaseResponse[dict],
    status_code=status.HTTP_201_CREATED
)
async def upload_knowledge(
    *,
    db: Session = Depends(get_db),
    files: List[UploadFile] = File(...),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    上传文档到知识库，支持多文件上传。
        请求头：Authorization: Bearer <access_token>
                Content-Type: multipart/form-data
        请求体：file: 上传的文件列表（支持pdf, docx, doc, txt, md, excel格式）
        响应体：{
            "code": 0,
            "msg": "批量上传完成",
            "data": {
                "total_files": 5,
                "successful_uploads": 4,
                "failed_uploads": 1,
                "success_details": [
                    {
                        "file_name": "doc1.pdf",
                        "knowledge_id": "uuid1",
                        "file_size": 1024
                    },
                    {
                        "file_name": "doc2.docx",
                        "knowledge_id": "uuid2",
                        "file_size": 2048
                    }
                ],
                "failed_details": [
                    {
                        "file_name": "doc3.txt",
                        "error": "文件格式不支持"
                    }
                ]
            }
        }
    """
    if not files:
        raise HTTPException(status_code=400, detail="没有提供文件")
    
    if len(files) > 50:  # 限制单次上传文件数量
        raise HTTPException(status_code=400, detail="单次最多上传50个文件")
    
    total_files = len(files)
    successful_uploads = []
    failed_uploads = []
    uploaded_file_paths = []  # 用于回滚时清理文件
    
    logger.info(f"开始批量上传 {total_files} 个文件")
    
    try:
        # 并发处理多个文件上传
        upload_tasks = []
        
        for file in files:
            task = asyncio.create_task(
                process_single_file_upload(file, db, uploaded_file_paths)
            )
            upload_tasks.append((file.filename, task))
        
        # 等待所有上传任务完成
        for filename, task in upload_tasks:
            try:
                result = await task
                if result['success']:
                    successful_uploads.append(result['data'])
                    logger.info(f"文件上传成功: {filename}")
                else:
                    failed_uploads.append({
                        'file_name': filename,
                        'error': result['error']
                    })
                    logger.error(f"文件上传失败: {filename}, 错误: {result['error']}")
            except Exception as e:
                failed_uploads.append({
                    'file_name': filename,
                    'error': str(e)
                })
                logger.error(f"文件上传异常: {filename}, 错误: {str(e)}")
        
        response_data = {
            "total_files": total_files,
            "successful_uploads": len(successful_uploads),
            "failed_uploads": len(failed_uploads),
            "success_details": successful_uploads,
            "failed_details": failed_uploads
        }
        
        if len(successful_uploads) == 0:
            return BaseResponse(code=1, msg="所有文件上传失败", data=response_data)
        elif len(failed_uploads) == 0:
            return BaseResponse(code=0, msg="所有文件上传成功", data=response_data)
        else:
            return BaseResponse(code=0, msg="批量上传完成，部分文件失败", data=response_data)
            
    except Exception as e:
        logger.error(f"批量上传过程中发生严重错误: {str(e)}")
        # 清理已上传的文件
        await cleanup_uploaded_files(uploaded_file_paths)
        raise HTTPException(status_code=500, detail=f"批量上传失败: {str(e)}")

@router.get(
    "/",
    response_model=KnowledgeListResponse
)
async def get_all_knowledge(
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, description="页码，从1开始"),
    limit: int = Query(10, ge=1, le=100, description="每页数量"),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取所有知识列表，支持分页查询。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            -page=1     // 可选，默认第1页
            -limit=10   // 可选，默认每页10条
        响应体：{
            "code": 0,
            "msg": "获取知识库成功",
            "count": 25,  // 总记录数
            "data": [
                {
                    "id": "uuid",
                    "file_name": "example.pdf",
                    "file_type": "pdf",
                    "upload_at": "2025-05-30T12:34:56",
                    "file_size": 1024
                }
            ]
        }
    """
    try:
        if page < 1:
            page = 1
        skip = (page - 1) * limit  # 计算跳过的条数
        
        # 获取所有数据用于计数
        knowledge_all = knowledge_service.get_all_knowledge(db)
        total_count = len(knowledge_all)
        
        # 分页处理
        start_index = skip
        end_index = min(start_index + limit, total_count)
        paginated_knowledge = knowledge_all[start_index:end_index]
        
        response = KnowledgeListResponse(
            code=0,
            msg="列表获取成功",
            count=total_count,
            data=paginated_knowledge
        )
        
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取文档列表失败: {str(e)}")

@router.get(
    "/{knowledge_id}",
    response_model=BaseResponse[dict]
)
async def get_knowledge_detail(
    knowledge_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取知识详细信息。
        请求头：Authorization: Bearer <access_token>
        路径参数：knowledge_id: 知识ID
        响应体：{
            "code": 0,
            "msg": "获取文档详情成功",
            "data": {
                "id": "uuid",
                "file_name": "example.pdf",
                "file_type": "pdf",
                "file_path": "/file_storage/knowledge/example.pdf",
                "content": "文档内容...",
                "upload_at": "2025-05-30T12:34:56",
                "file_size": 1024
            }
        }
    """
    try:
        knowledge = knowledge_service.get_knowledge_by_id(db, knowledge_id)
        if not knowledge:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        return BaseResponse(code=0, msg="获取文档详情成功", data=knowledge)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取文档详情失败: {str(e)}")

@router.get(
    "/{knowledge_id}/chunks",
    response_model=BaseResponse[List[dict]]
)
async def get_knowledge_chunks(
    knowledge_id: str,
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取知识的所有片段。
        请求头：Authorization: Bearer <access_token>
        路径参数：knowledge_id: 知识ID
        查询参数：skip=0&limit=100
        响应体：{
            "code": 0,
            "msg": "获取文档块成功",
            "data": [
                {
                    "id": "uuid",
                    "chunk_index": 0,
                    "content": "文档块内容...",
                    "created_at": "2025-05-30T12:34:56",
                    "has_embedding": true
                }
            ]
        }
    """
    try:
        chunks = knowledge_service.get_knowledge_chunks(db, knowledge_id, skip, limit)
        return BaseResponse(code=0, msg="获取文档块成功", data=chunks)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取文档块失败: {str(e)}")

@router.get(
    "/search/similarity",
    response_model=KnowledgeListResponse
)
async def search_similar_chunks(
    *,
    db: Session = Depends(get_db),
    query: str = Query("", description="搜索查询，为空时返回所有知识库文档信息"),
    page: int = Query(1, ge=1, description="页码，从1开始"),
    limit: int = Query(10, ge=1, le=50, description="每页数量"),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    基于语义相似度搜索知识片段，支持分页查询。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            -query=人工智能     // 可选，搜索关键词，为空时返回所有文档
            -page=1            // 可选，默认第1页
            -limit=10          // 可选，默认每页10条
        响应体：{
            "code": 0,
            "msg": "搜索完成",
            "count": 25,  // 总记录数
            "data": [
                {
                    "knowledge_id": "uuid",
                    "file_name": "example.pdf",
                    "content": "相关内容片段...",
                    "similarity": 0.8523,
                    "chunk_index": 2
                }
            ]
        }
    """
    try:
        if page < 1:
            page = 1
        
        # 当query为空时，返回所有知识库文档信息
        if not query.strip():
            all_knowledge = knowledge_service.get_all_knowledge(db)
            total_count = len(all_knowledge)
            
            skip = (page - 1) * limit
            start_index = skip
            end_index = min(start_index + limit, total_count)
            paginated_knowledge = all_knowledge[start_index:end_index]
            
            response = KnowledgeListResponse(
                code=0,
                msg="获取所有知识库文档信息",
                count=total_count,
                data=paginated_knowledge
            )
            
            return response
        
        # 语义相似度搜索
        # 注意：语义搜索通常返回最相关的top_k结果，这里我们先获取更多结果然后分页
        top_k = page * limit + 50  # 获取足够的结果用于分页
        all_results = await knowledge_service.search_similar_async(
            query=query.strip(),
            db=db,
            top_k=top_k
        )
        
        # 分页处理
        skip = (page - 1) * limit
        start_index = skip
        end_index = min(start_index + limit, len(all_results))
        paginated_results = all_results[start_index:end_index]
        
        response = KnowledgeListResponse(
            code=0,
            msg="搜索完成",
            count=len(all_results),
            data=paginated_results
        )
        
        return response
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")

@router.get(
    "/search/content",
    response_model=KnowledgeListResponse
)
async def search_knowledge_by_content(
    query: str = Query("", description="搜索查询，为空时返回所有知识库文档信息"),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, description="页码，从1开始"),
    limit: int = Query(10, ge=1, le=100, description="每页数量"),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    基于文本内容搜索知识，支持分页查询。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            -query=人工智能     // 可选，搜索关键词，为空时返回所有文档
            -page=1            // 可选，默认第1页
            -limit=10          // 可选，默认每页10条
        响应体：{
            "code": 0,
            "msg": "内容搜索完成",
            "count": 25,  // 总记录数
            "data": [
                {
                    "id": "uuid",
                    "file_name": "example.pdf",
                    "file_type": "pdf",
                    "upload_at": "2025-05-30T12:34:56",
                    "file_size": 1024,
                    "content_preview": "内容预览..."
                }
            ]
        }
    """
    try:
        if page < 1:
            page = 1
        skip = (page - 1) * limit  # 计算跳过的条数
        
        # 当query为空时，返回所有知识库文档信息（分页）
        if not query.strip():
            all_knowledge = knowledge_service.get_all_knowledge(db)
            total_count = len(all_knowledge)
            
            start_index = skip
            end_index = min(start_index + limit, total_count)
            paginated_knowledge = all_knowledge[start_index:end_index]
            
            response = KnowledgeListResponse(
                code=0,
                msg="获取所有知识库文档信息",
                count=total_count,
                data=paginated_knowledge
            )
            
            return response
        
        # 获取搜索结果总数（不分页）
        all_results = knowledge_service.search_knowledge_by_content(
            db=db,
            search_term=query,
            skip=0,
            limit=1000000  # 获取所有结果用于计数
        )
        total_count = len(all_results)
        
        # 搜索当前页内容
        current_page_results = knowledge_service.search_knowledge_by_content(
            db=db,
            search_term=query,
            skip=skip,
            limit=limit
        )
        
        response = KnowledgeListResponse(
            code=0,
            msg="内容搜索完成",
            count=total_count,
            data=current_page_results
        )
        
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"内容搜索失败: {str(e)}")

@router.get(
    "/search/type",
    response_model=KnowledgeListResponse
)
async def get_knowledge_by_type(
    type: str = Query(..., min_length=1, max_length=10),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, description="页码，从1开始"),
    limit: int = Query(10, ge=1, le=100, description="每页数量"),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    根据文件类型获取知识列表，支持分页查询。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            -type=pdf          // 必填，文件类型
            -page=1            // 可选，默认第1页
            -limit=10          // 可选，默认每页10条
        响应体：{
            "code": 0,
            "msg": "获取指定类型知识列表成功",
            "count": 25,  // 总记录数
            "data": [
                {
                    "id": "uuid",
                    "file_name": "example.pdf",
                    "file_type": "pdf",
                    "upload_at": "2025-05-30T12:34:56",
                    "file_size": 1024
                }
            ]
        }
    """
    try:
        if type not in ALLOWED_FILE_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件类型: {type}。支持的类型: {', '.join(ALLOWED_FILE_TYPES.keys())}"
            )
        
        if page < 1:
            page = 1
        skip = (page - 1) * limit  # 计算跳过的条数
        
        logger.info(f"获取类型为 {type} 的知识，页码 {page}，每页 {limit} 条")
        
        # 获取总数（不分页）
        all_results = knowledge_service.get_knowledge_by_type(
            db=db,
            file_type=type,
            skip=0,
            limit=1000000  # 获取所有结果用于计数
        )
        total_count = len(all_results)
        
        # 获取当前页的数据
        current_page_results = knowledge_service.get_knowledge_by_type(
            db=db,
            file_type=type,
            skip=skip,
            limit=limit
        )
        
        response = KnowledgeListResponse(
            code=0,
            msg="获取指定类型文档成功",
            count=total_count,
            data=current_page_results
        )
        
        return response
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取指定类型文档失败: {str(e)}")

@router.delete(
    "/{knowledge_id}",
    response_model=BaseResponse[dict]
)
async def delete_knowledge(
    knowledge_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    删除指定知识。
        请求头：Authorization: Bearer <access_token>
        路径参数：knowledge_id: 知识ID
        响应体：{
            "code": 0,
            "msg": "文档删除成功",
            "data": {
                "deleted_id": "uuid"
            }
        }
    """
    try:
        # 先获取文档信息，包含文件路径
        knowledge = knowledge_service.get_knowledge_by_id(db, knowledge_id)
        if not knowledge:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        file_path = knowledge.get('file_path')
        
        # 删除数据库记录
        success = knowledge_service.delete_knowledge(knowledge_id, db)
        if not success:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        # 删除物理文件
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"成功删除物理文件: {file_path}")
            except OSError as e:
                logger.warning(f"删除物理文件失败: {file_path}, 错误: {str(e)}")
        else:
            logger.warning(f"物理文件不存在或路径为空: {file_path}")
        
        return BaseResponse(code=0, msg="文档删除成功", data={"deleted_id": knowledge_id})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文档删除失败: {str(e)}")

@router.get("/preview/{knowledge_id}", response_model=BaseResponse[str])
async def preview_knowledge_document(
    knowledge_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
) -> Any:
    """
    预览指定知识库文件。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            knowledge_id: str - 知识库文档ID (UUID)
        请求体：无
        响应体：{
            "code": 0,
            "msg": "获取预览成功",
            "data": "<HTML格式的文档预览内容>"
        }
    """
    try:
        knowledge_doc_id = uuid.UUID(knowledge_id)
    except ValueError:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>无效的文档ID</h4>
            <p style='margin: 0;'>知识库文档ID格式不正确。</p>
        </div>
        """
        return BaseResponse(code=1, msg="无效的知识库文档ID", data=error_html)

    db_file = knowledge_manager.get(db, id=knowledge_doc_id)
    if not db_file:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>文档未找到</h4>
            <p style='margin: 0;'>未找到知识库文档记录 (ID: {html.escape(knowledge_id)})</p>
        </div>
        """
        return BaseResponse(code=1, msg="未找到知识库文档记录", data=error_html)

    if not db_file.file_path or not os.path.exists(db_file.file_path):
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>文件未找到</h4>
            <p style='margin: 0;'>服务器上未找到文件: <strong>{html.escape(db_file.file_name)}</strong> (ID: {html.escape(knowledge_id)})</p>
        </div>
        """
        return BaseResponse(code=1, msg="服务器上未找到文件", data=error_html)

    file_ext = db_file.file_type.lower()

    content_html_inner = ""
    success_preview = False
    message_preview = "预览生成失败"

    if file_ext in ['doc', 'docx']:
        success_preview, message_preview, content_html_inner = file_service.preview_regulation_document(
            db_file.file_path, 
            db_file.file_name
        )
    elif file_ext in ['txt', 'md']:
        try:
            with open(db_file.file_path, 'r', encoding='utf-8', errors='replace') as f:
                plain_text_content = f.read(2000) 
            escaped_text = html.escape(plain_text_content)
            content_html_inner = f"""
            <div class="text-preview-content" style="max-height: 500px; overflow-y: auto; border: 1px solid #ccc; padding: 10px; background: #f9f9f9;">
                <pre style="white-space: pre-wrap; word-wrap: break-word; margin: 0;">{escaped_text}</pre>
                { '...' if len(plain_text_content) == 2000 else '' }
            </div>
            """
            success_preview = True
            message_preview = f"纯文本预览已生成 (最多显示2000字符)。"
        except Exception as e:
            logger.error(f"读取文本/Markdown文件预览失败 (ID: {knowledge_id}): {str(e)}")
            content_html_inner = f"<p>读取文件内容进行预览时出错: {html.escape(str(e))}</p>"
            message_preview = "读取文件内容进行预览时出错。"
    else:
        # TODO: 其他类型文件 (e.g., pdf, xlsx, xls)
        message_preview = f"文件类型 '{html.escape(file_ext)}' 的预览功能当前不受支持。"
        content_html_inner = f"<p>{html.escape(message_preview)}</p>"
        success_preview = False 

    preview_html_outer = f"""
    <div class='knowledge-preview' style='font-family: Arial, sans-serif; line-height: 1.6; color: #333;'>
        <div class='preview-header' style='background-color: #e7f3ff; padding: 15px; border-radius: 6px 6px 0 0; border-bottom: 2px solid #007bff;'>
            <h3 style='margin: 0; color: #007bff; font-size: 1.2em;'>
                知识库文档预览
            </h3>
            <p style='margin: 5px 0 0 0; color: #6c757d; font-size: 0.9em;'>
                文档名称：<strong>{html.escape(db_file.file_name)}</strong>
                <br>文件类型：{html.escape(db_file.file_type)}
                <br>上传时间：{db_file.uploaded_at.strftime('%Y-%m-%d %H:%M:%S') if db_file.uploaded_at else '未知'}
            </p>
        </div>
        
        <div class='preview-content' style='background-color: #ffffff; padding: 20px; border: 1px solid #dee2e6; border-top: none; max-height: 600px; overflow-y: auto;'>
            {content_html_inner}
        </div>
        
        <div class='preview-footer' style='background-color: #f8f9fa; padding: 10px 15px; border-radius: 0 0 6px 6px; border-top: 1px solid #dee2e6; margin-top: -1px;'>
            <small style='color: #6c757d; font-size: 0.8em;'>
                {html.escape(message_preview)}
            </small>
        </div>
    </div>
    """
    
    return BaseResponse(code=0 if success_preview else 1, msg=message_preview, data=preview_html_outer)

@router.get("/download/{knowledge_id}", response_class=FileResponse)
async def download_knowledge_document(
    knowledge_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
):
    """
    下载知识库文档。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            knowledge_id: str - 知识库文档ID (UUID)
        请求体：无
        响应体：文件下载流（Content-Type根据文件类型动态设置）
    """
    try:
        knowledge_doc_id = uuid.UUID(knowledge_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的知识库文档ID格式")

    db_file = knowledge_manager.get(db, id=knowledge_doc_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="未找到知识库文档")
    
    if not db_file.file_path or not os.path.exists(db_file.file_path):
        logger.error(f"服务器上未找到知识库文档文件: {db_file.file_path} (ID: {knowledge_id})")
        raise HTTPException(status_code=404, detail="服务器上未找到文件实体")
    
    media_type = ALLOWED_FILE_TYPES.get(db_file.file_type.lower())
    if not media_type:
        logger.warning(f"未知的文件类型媒体类型: {db_file.file_type} (知识库ID: {knowledge_id})。回退到 'application/octet-stream'。")
        media_type = 'application/octet-stream'
        
    return FileResponse(
        path=db_file.file_path, 
        filename=db_file.file_name, 
        media_type=media_type
    )

@router.get(
    "/stats/all",
    response_model=BaseResponse[dict]
)
async def get_knowledge_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取知识库统计信息。
        请求头：Authorization: Bearer <access_token>
        响应体：{
            "code": 0,
            "msg": "获取统计信息成功",
            "data": {
                "total_knowledge": 10,
                "total_chunks": 150,
                "knowledge_by_type": {
                    "pdf": 5,
                    "docx": 3,
                    "txt": 2
                },
                "total_size": 1048576
            }
        }
    """
    try:
        # 获取所有文档
        knowledge_list = knowledge_service.get_all_knowledge(db)
        
        # 统计文档类型
        type_stats = {}
        total_size = 0
        
        for doc in knowledge_list:
            file_type = doc['file_type']
            type_stats[file_type] = type_stats.get(file_type, 0) + 1
            total_size += doc.get('file_size', 0)
        
        # 统计总的文档块数量
        total_chunks = knowledge_chunk_manager.get_total_count(db)
        
        stats = {
            "total_knowledge": len(knowledge_list),
            "total_chunks": total_chunks,
            "knowledge_by_type": type_stats,
            "total_size": total_size
        }
        
        return BaseResponse(code=0, msg="获取统计信息成功", data=stats)
    except Exception as e:
        logger.error(f"获取统计信息失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取统计信息失败: {str(e)}")
    
@router.get(
    "/search/semantic",
    response_model=BaseResponse[List[dict]]
)
async def search_knowledge_by_semantic(
    *,
    db: Session = Depends(get_db),
    query: str = Query(..., min_length=1, description="语义搜索查询"),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    基于语义相似度搜索知识文档，返回匹配度前15的chunk所关联的知识文档信息。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            -query=人工智能技术     // 必填，语义搜索查询词
        响应体：{
            "code": 0,
            "msg": "语义搜索完成",
            "data": [
                {
                    "knowledge_id": "uuid",
                    "file_name": "example.pdf",
                    "file_type": "pdf",
                    "upload_at": "2025-05-30T12:34:56",
                    "file_size": 1024,
                    "best_similarity": 0.8523,
                    "best_chunk_index": 2,
                    "best_chunk_content": "最相关的文档片段内容...",
                    "matched_chunk_indices": [2, 5, 8]
                }
            ]
        }
    """
    try:
        # 获取前15个最相似的chunk
        similar_chunks = await knowledge_service.search_similar_async(
            query=query.strip(),
            db=db,
            top_k=15
        )
        
        if not similar_chunks:
            return BaseResponse(code=0, msg="未找到相关文档", data=[])
        
        # 按knowledge_id分组，收集每个文档的所有匹配chunk
        knowledge_dict = {}
        for chunk in similar_chunks:
            knowledge_id = chunk['knowledge_id']
            
            if knowledge_id not in knowledge_dict:
                # 获取文档详细信息
                knowledge_detail = knowledge_service.get_knowledge_by_id(db, knowledge_id)
                if knowledge_detail:
                    knowledge_dict[knowledge_id] = {
                        'knowledge_id': knowledge_id,
                        'file_name': knowledge_detail['file_name'],
                        'file_type': knowledge_detail['file_type'],
                        'upload_at': knowledge_detail['upload_at'],
                        'file_size': knowledge_detail['file_size'],
                        'best_similarity': chunk['similarity'],
                        'best_chunk_index': chunk['chunk_index'],
                        'best_chunk_content': chunk['content'][:200] + "..." if len(chunk['content']) > 200 else chunk['content'],
                        'matched_chunk_indices': [chunk['chunk_index']],
                        'all_matched_chunks': [chunk]
                    }
            else:
                # 添加到已存在的文档记录中
                knowledge_dict[knowledge_id]['matched_chunk_indices'].append(chunk['chunk_index'])
                knowledge_dict[knowledge_id]['all_matched_chunks'].append(chunk)
                
                # 更新最佳匹配信息（如果当前chunk相似度更高）
                if chunk['similarity'] > knowledge_dict[knowledge_id]['best_similarity']:
                    knowledge_dict[knowledge_id]['best_similarity'] = chunk['similarity']
                    knowledge_dict[knowledge_id]['best_chunk_index'] = chunk['chunk_index']
                    knowledge_dict[knowledge_id]['best_chunk_content'] = chunk['content'][:200] + "..." if len(chunk['content']) > 200 else chunk['content']
        
        # 按最佳相似度排序，最多返回10个文档
        result_list = []
        for knowledge_id, knowledge_info in knowledge_dict.items():
            # 按chunk_index排序matched_chunk_indices
            knowledge_info['matched_chunk_indices'].sort()
            
            # 清理临时字段
            del knowledge_info['all_matched_chunks']
            
            result_list.append(knowledge_info)
        
        result_list.sort(key=lambda x: x['best_similarity'], reverse=True)
        result_list = result_list[:10]
        
        return BaseResponse(
            code=0, 
            msg=f"语义搜索完成，找到{len(result_list)}个相关文档", 
            data=result_list
        )
        
    except Exception as e:
        logger.error(f"语义搜索失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"语义搜索失败: {str(e)}")

@router.get(
    "/preview/{knowledge_id}/chunks",
    response_model=BaseResponse[str]
)
async def preview_knowledge_with_highlighted_chunks(
    knowledge_id: str,
    chunk_indices: str = Query(..., description="要高亮的文档块索引列表，用逗号分隔，如：1,3,5"),
    best_chunk_index: Optional[int] = Query(None, description="相似度最高的chunk索引，用于自动滚动"),
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
) -> Any:
    """
    预览知识文档并高亮指定的多个文档块。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            knowledge_id: str - 知识库文档ID (UUID)
        查询参数：
            chunk_indices: str - 要高亮的文档块索引列表，用逗号分隔 (如: 1,3,5)
            best_chunk_index: int - 可选，相似度最高的chunk索引，用于自动滚动
        响应体：{
            "code": 0,
            "msg": "获取高亮预览成功",
            "data": "<HTML格式的文档预览内容，包含高亮的chunks>"
        }
    """
    try:
        knowledge_doc_id = uuid.UUID(knowledge_id)
    except ValueError:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>无效的文档ID</h4>
            <p style='margin: 0;'>知识库文档ID格式不正确。</p>
        </div>
        """
        return BaseResponse(code=1, msg="无效的知识库文档ID", data=error_html)

    # 解析chunk索引列表
    try:
        highlight_indices = []
        for idx_str in chunk_indices.split(','):
            idx_str = idx_str.strip()
            if idx_str:
                highlight_indices.append(int(idx_str))
        
        if not highlight_indices:
            raise ValueError("索引列表为空")
            
        # 去重并排序
        highlight_indices = sorted(list(set(highlight_indices)))
        
    except ValueError as e:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>无效的块索引</h4>
            <p style='margin: 0;'>块索引格式不正确: {html.escape(str(e))}</p>
        </div>
        """
        return BaseResponse(code=1, msg="无效的块索引格式", data=error_html)

    # 获取文档信息
    db_file = knowledge_manager.get(db, id=knowledge_doc_id)
    if not db_file:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>文档未找到</h4>
            <p style='margin: 0;'>未找到知识库文档记录 (ID: {html.escape(knowledge_id)})</p>
        </div>
        """
        return BaseResponse(code=1, msg="未找到知识库文档记录", data=error_html)

    # 获取所有chunks用于完整预览
    all_chunks = knowledge_chunk_manager.get_multi_by_knowledge(
        db, knowledge_id=knowledge_doc_id, skip=0, limit=1000
    )
    
    if not all_chunks:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #721c24;'>文档内容未找到</h4>
            <p style='margin: 0;'>该文档没有可用的文档块内容</p>
        </div>
        """
        return BaseResponse(code=1, msg="该文档没有可用的文档块内容", data=error_html)

    # 按chunk_index排序
    all_chunks.sort(key=lambda x: x.chunk_index)
    
    # 验证要高亮的索引是否存在
    existing_indices = [chunk.chunk_index for chunk in all_chunks]
    valid_highlight_indices = [idx for idx in highlight_indices if idx in existing_indices]
    invalid_indices = [idx for idx in highlight_indices if idx not in existing_indices]
    
    if not valid_highlight_indices:
        error_html = f"""
        <div class='preview-error' style='padding: 20px; background-color: #fff3cd; color: #856404; border: 1px solid #ffeaa7; border-radius: 4px;'>
            <h4 style='margin: 0 0 10px 0; color: #856404;'>文档块未找到</h4>
            <p style='margin: 0;'>指定的文档块索引都不存在: {', '.join(map(str, highlight_indices))}</p>
        </div>
        """
        return BaseResponse(code=1, msg="指定的文档块索引都不存在", data=error_html)
    
    # 确定要滚动到的chunk：优先使用best_chunk_index，否则使用第一个高亮块
    target_scroll_index = None
    if best_chunk_index is not None and best_chunk_index in valid_highlight_indices:
        target_scroll_index = best_chunk_index
    else:
        target_scroll_index = valid_highlight_indices[0]
    
    target_scroll_id = f"highlight-chunk-{target_scroll_index}"
    
    # 生成HTML内容，高亮指定的chunks
    content_html_parts = []
    
    for chunk in all_chunks:
        escaped_content = html.escape(chunk.content)
        
        if chunk.chunk_index in valid_highlight_indices:
            # 确定是否为最高相似度的chunk
            is_best_chunk = (best_chunk_index is not None and chunk.chunk_index == best_chunk_index)
            
            # 高亮目标chunk
            chunk_id = f"highlight-chunk-{chunk.chunk_index}"
            
            # 为最高相似度的chunk使用不同的样式
            if is_best_chunk:
                chunk_html = f"""
                <div id="{chunk_id}" class="chunk-highlight-best" style="background-color: #d1ecf1; border: 3px solid #17a2b8; border-radius: 6px; padding: 15px; margin: 10px 0; position: relative; box-shadow: 0 2px 8px rgba(23,162,184,0.3);">
                    <div class="chunk-label" style="position: absolute; top: -10px; left: 10px; background-color: #17a2b8; color: #fff; padding: 2px 8px; border-radius: 4px; font-size: 0.8em; font-weight: bold;">
                        🎯 最佳匹配块 #{chunk.chunk_index}
                    </div>
                    <div style="white-space: pre-wrap; word-wrap: break-word; font-family: 'Courier New', monospace; font-size: 0.9em; line-height: 1.5; margin-top: 10px;">
                        {escaped_content}
                    </div>
                </div>
                """
            else:
                chunk_html = f"""
                <div id="{chunk_id}" class="chunk-highlight" style="background-color: #fff3cd; border: 2px solid #ffc107; border-radius: 6px; padding: 15px; margin: 10px 0; position: relative;">
                    <div class="chunk-label" style="position: absolute; top: -10px; left: 10px; background-color: #ffc107; color: #212529; padding: 2px 8px; border-radius: 4px; font-size: 0.8em; font-weight: bold;">
                        匹配块 #{chunk.chunk_index}
                    </div>
                    <div style="white-space: pre-wrap; word-wrap: break-word; font-family: 'Courier New', monospace; font-size: 0.9em; line-height: 1.5; margin-top: 10px;">
                        {escaped_content}
                    </div>
                </div>
                """
        else:
            # 普通chunk
            chunk_html = f"""
            <div class="chunk-normal" style="background-color: #f8f9fa; border: 1px solid #dee2e6; border-radius: 4px; padding: 12px; margin: 8px 0;">
                <div class="chunk-label" style="color: #6c757d; font-size: 0.75em; margin-bottom: 5px; font-weight: bold;">
                    块 #{chunk.chunk_index}
                </div>
                <div style="white-space: pre-wrap; word-wrap: break-word; font-family: 'Courier New', monospace; font-size: 0.85em; line-height: 1.4; color: #495057;">
                    {escaped_content}
                </div>
            </div>
            """
        
        content_html_parts.append(chunk_html)
    
    content_html_inner = "".join(content_html_parts)
    
    # 构建高亮索引显示字符串
    highlight_indices_str = ', '.join([f"#{idx}" for idx in valid_highlight_indices])
    warning_message = ""
    if invalid_indices:
        warning_message = f"<br><span style='color: #dc3545;'>⚠️ 不存在的块索引: {', '.join(map(str, invalid_indices))}</span>"
    
    # 构建滚动目标提示信息
    scroll_info = ""
    if best_chunk_index is not None and best_chunk_index in valid_highlight_indices:
        scroll_info = f"<br>🎯 将自动滚动到相似度最高的块: <strong>#{best_chunk_index}</strong>"
    else:
        scroll_info = f"<br>📍 将自动滚动到第一个匹配块: <strong>#{target_scroll_index}</strong>"
    
    # 构建完整的预览HTML
    preview_html_outer = f"""
    <div class='knowledge-preview-highlighted' style='font-family: Arial, sans-serif; line-height: 1.6; color: #333;'>
        <div class='preview-header' style='background-color: #e7f3ff; padding: 15px; border-radius: 6px 6px 0 0; border-bottom: 2px solid #007bff;'>
            <h3 style='margin: 0; color: #007bff; font-size: 1.2em;'>
                知识库文档预览 - 多块高亮显示
            </h3>
            <p style='margin: 5px 0 0 0; color: #6c757d; font-size: 0.9em;'>
                文档名称：<strong>{html.escape(db_file.file_name)}</strong>
                <br>文件类型：{html.escape(db_file.file_type)}
                <br>高亮块索引：<span style="background-color: #ffc107; padding: 2px 6px; border-radius: 3px; color: #212529; font-weight: bold;">{highlight_indices_str}</span>{warning_message}{scroll_info}
                <br>上传时间：{db_file.uploaded_at.strftime('%Y-%m-%d %H:%M:%S') if db_file.uploaded_at else '未知'}
            </p>
        </div>
        
        <div class='preview-content' style='background-color: #ffffff; padding: 20px; border: 1px solid #dee2e6; border-top: none; max-height: 700px; overflow-y: auto;'>
            <div class="chunk-navigation" style="background-color: #f1f3f4; padding: 10px; border-radius: 4px; margin-bottom: 15px; text-align: center;">
                <small style="color: #5f6368; font-size: 0.85em;">
                    🎯 高亮显示 {len(valid_highlight_indices)} 个匹配块，总共 {len(all_chunks)} 个文档块
                    <br>页面将自动滚动到{"相似度最高的块" if best_chunk_index is not None and best_chunk_index in valid_highlight_indices else "第一个匹配块"}
                </small>
            </div>
            {content_html_inner}
        </div>
        
        <div class='preview-footer' style='background-color: #f8f9fa; padding: 10px 15px; border-radius: 0 0 6px 6px; border-top: 1px solid #dee2e6; margin-top: -1px;'>
            <small style='color: #6c757d; font-size: 0.8em;'>
                ✨ 多块高亮预览已生成，匹配的 {len(valid_highlight_indices)} 个文档块已用{"黄色和蓝色" if best_chunk_index is not None and best_chunk_index in valid_highlight_indices else "黄色"}背景标识。共显示 {len(all_chunks)} 个文档块。
            </small>
        </div>
        
        <script>
            // 自动滚动到目标chunk（相似度最高的或第一个高亮的）
            setTimeout(function() {{
                const targetChunk = document.getElementById('{target_scroll_id}');
                if (targetChunk) {{
                    targetChunk.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                    // 添加一个短暂的闪烁效果来吸引注意力
                    // targetChunk.style.transition = 'box-shadow 0.5s ease-in-out';
                    // targetChunk.style.boxShadow = '0 0 20px rgba(23,162,184,0.8)';
                    // setTimeout(function() {{
                    //     targetChunk.style.boxShadow = '';
                    // }}, 2000);
                }}
            }}, 500);
        </script>
    </div>
    """
    # TODO:
    success_msg = f"获取多块高亮预览成功，高亮块索引: {highlight_indices_str}"
    if best_chunk_index is not None and best_chunk_index in valid_highlight_indices:
        success_msg += f"，将滚动到相似度最高的块 #{best_chunk_index}"
    if invalid_indices:
        success_msg += f"，忽略无效索引: {', '.join(map(str, invalid_indices))}"
    
    return BaseResponse(
        code=0, 
        msg=success_msg, 
        data=preview_html_outer
    )

@router.get(
    "/preview/{knowledge_id}/chunk/{chunk_index}",
    response_model=BaseResponse[str]
)
async def preview_knowledge_with_highlighted_chunk(
    knowledge_id: str,
    chunk_index: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
) -> Any:
    """
    预览知识文档并高亮指定的文档块（单块版本，向后兼容）。
    """
    # 调用新的多块高亮接口
    return await preview_knowledge_with_highlighted_chunks(
        knowledge_id=knowledge_id,
        chunk_indices=str(chunk_index),
        db=db,
        current_user=current_user
    )