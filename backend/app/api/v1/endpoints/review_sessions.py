from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import crud
from app.schemas.sch_base_response import BaseResponse
from app.schemas.sch_review_session import (
    ReviewSession, 
    ReviewSessionCreate, 
    ReviewSessionUpdate, 
    ReviewSessionDetail, 
    ReviewSessionList
)
from app.schemas.sch_user import User
from app.api.v1 import deps
from app.db.db_session import get_db
from app.core.config import get_logger

logger = get_logger(__name__)

router = APIRouter()

@router.post("/", 
    response_model=BaseResponse[ReviewSession],
    status_code=status.HTTP_201_CREATED
)
def create_review_session(
    *,
    db: Session = Depends(get_db),
    session_in: ReviewSessionCreate,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    为当前用户创建一个新的审查会话。
        请求头：Authorization: Bearer <access_token>
                Content-Type: application/json
        请求体：{
            "name": "string",           // 必需，审查会话名称
            "review_topic": "string",   // 必需，审查专项主题
        }
        响应体：{
            "code": 0,
            "msg": "创建成功",
            "data": {
                "id": 1,
                "name": "string",
                "status": "待处理",
                "review_topic": "string",
                "owner_id": 1,
                "created_at": "2025-05-25T10:00:00",
                "updated_at": "2025-05-25T10:00:00"
            }
        }
    """
    review_session = crud.review_session_manager.create_with_owner(
        db=db, obj_in=session_in, owner_id=current_user.id
    )
    return BaseResponse(code=0, msg="创建成功", data=review_session)

@router.get("/", response_model=ReviewSessionList)
def read_review_sessions(
    db: Session = Depends(get_db),
    page: int = 1,
    limit: int = 10,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取当前用户的所有审查会话，支持分页查询。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            -page=1     // 可选，默认第1页
            -limit=10   // 可选，默认每页10条
        响应体：{
            "code": 0,
            "msg": "列表获取成功",
            "count": 25,  // 总记录数
            "data": [
                {
                    "id": 1,
                    "name": "string",
                    "status": "待处理",
                    "review_topic": "string",
                    "owner_id": 1,
                    "created_at": "2025-05-25T10:00:00",
                    "updated_at": "2025-05-25T10:00:00"
                }
            ]
        }
    """
    if page < 1:
        page = 1
    skip = (page - 1) * limit # 计算跳过的条数
    
    sessions_for_this_page = crud.review_session_manager.get_multi_by_owner(
        db=db, owner_id=current_user.id, skip=skip, limit=limit
    )
    sessions_all = crud.review_session_manager.get_multi_by_owner(
        db=db, owner_id=current_user.id, skip=0, limit=1000000
    )

    response = ReviewSessionList(
        code=0,
        msg="列表获取成功",
        count=len(sessions_all),
        data=sessions_for_this_page,
    )
    return response

@router.get("/{review_session_id}", response_model=BaseResponse[ReviewSessionDetail])
def read_review_session(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取指定审查会话的详细信息。
        请求头：Authorization: Bearer <access_token>
        路径参数：review_session_id=1   // 必需，审查会话ID
        响应体：{
            "code": 0,
            "msg": "获取成功",
            "data": {
                "id": 1,
                "name": "string",
                "status": "待处理",
                "review_topic": "string",
                "owner_id": 1,
                "created_at": "2025-05-25T10:00:00",
                "updated_at": "2025-05-25T10:00:00",
                "regulations_summary_for_prompt": "string",
                "datasets_schema_for_prompt": "string",
                "supplementary_infos": "string",
                "final_report_content": "string",
                "final_report_path": "string",
                "regulation_documents": [],
                "dataset_files": [],
                "risk_items": [],
                "conversations": []
            }
        }
    """
    session = crud.review_session_manager.get(db=db, id=review_session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"未找到审查会话{review_session_id}")
    if session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user): 
        raise HTTPException(status_code=403, detail="当前用户无权访问此审查会话")
    
    return BaseResponse(code=0, msg="获取成功", data=session)

@router.put("/{review_session_id}", response_model=BaseResponse[ReviewSession])
def update_review_session(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    session_in: ReviewSessionUpdate,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    更新指定的审查会话信息。
        请求头：Authorization: Bearer <access_token>
                Content-Type: application/json
        路径参数：review_session_id=1   // 必需，审查会话ID
        请求体：{
            "name": "string",           // 可选，审查会话名称
            "review_topic": "string",   // 可选，审查专项主题
            "status": "进行中",         // 可选，审查状态
            "supplementary_infos": "string",  // 可选，补充信息
        }
        响应体：{
            "code": 0,
            "msg": "更新成功",
            "data": {
                "id": 1,
                "name": "string",
                "status": "进行中",
                "review_topic": "string",
                "owner_id": 1,
                "created_at": "2025-05-25T10:00:00",
                "updated_at": "2025-05-25T10:30:00"
            }
        }
    """
    session = crud.review_session_manager.get(db=db, id=review_session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"未找到审查会话{review_session_id}")
    if session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="当前用户无权访问此审查会话")
    
    session = crud.review_session_manager.update(db=db, db_obj=session, obj_in=session_in)
    return BaseResponse(code=0, msg="更新成功", data=session)

@router.delete("/{review_session_id}", response_model=BaseResponse[dict])
def delete_review_session(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    删除指定的审查会话。
        请求头：Authorization: Bearer <access_token>
        路径参数：review_session_id=1   // 必需，审查会话ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "删除成功",
            "data": {
                "deleted_id": 1
            }
        }
    """
    session = crud.review_session_manager.get(db=db, id=review_session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"未找到审查会话{review_session_id}")
    if session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="当前用户无权访问此审查会话")
    try:
        crud.review_session_manager.remove(db=db, id=review_session_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")
    return {"code": 0, "msg": "删除成功", "data": {"deleted_id": review_session_id}}

@router.put("/{review_session_id}/setting", 
    response_model=BaseResponse[dict]
)
def update_review_session_setting(
    review_session_id: int,
    *,
    db: Session = Depends(get_db),
    setting_json: dict,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    更新审查会话的设置向导内容。
        请求头：Authorization: Bearer <access_token>
                Content-Type: application/json
        路径参数：review_session_id=int    // 必需，审查会话ID
        请求体：{
            "project_name": "xx项目名称",
            "date_start": "2025-06-01",
            "date_end": "2025-06-11",
            "selected_files": ["UUID1", "UUID2"],
            "goods": ["石油专用化工产品", "石油专用设备"],
            "source": ["内部企业采购", "外部企业采购"],
            "condition": ["补充的监督条件1", "补充的监督条件2"]
        }
        响应体：{
            "code": 0,
            "msg": "设置向导更新成功",
            "data": {"success": true}
        }
    """
    # 验证审查会话是否存在且属于当前用户
    db_review_session = crud.review_session_manager.get(db=db, id=review_session_id)
    if not db_review_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="审查会话不存在"
        )
    
    if db_review_session.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问该审查会话"
        )
    
    # 更新设置向导内容
    try:
        crud.review_session_manager.update_setting_json(
            db=db, 
            review_session_id=review_session_id, 
            setting_json=setting_json
        )
        return BaseResponse(code=0, msg="设置向导更新成功", data={"success": True})
    except Exception as e:
        logger.error(f"更新设置向导失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="更新设置向导失败"
        )

@router.get("/{review_session_id}/setting", 
    response_model=BaseResponse[dict]
)
def get_review_session_setting(
    review_session_id: int,
    *,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取审查会话的设置向导内容。
        请求头：Authorization: Bearer <access_token>
        路径参数：review_session_id=int    // 必需，审查会话ID
        响应体：{
            "code": 0,
            "msg": "获取设置向导成功",
            "data": {
                "project_name": "xx项目名称",
                "date_start": "2025-06-01",
                "date_end": "2025-06-11",
                "selected_files": ["UUID1", "UUID2"],
                "goods": ["石油专用化工产品", "石油专用设备"],
                "source": ["内部企业采购", "外部企业采购"],
                "condition": ["补充的监督条件1", "补充的监督条件2"]
            }
        }
    """
    # 验证审查会话是否存在且属于当前用户
    db_review_session = crud.review_session_manager.get(db=db, id=review_session_id)
    if not db_review_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="审查会话不存在"
        )
    
    if db_review_session.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问该审查会话"
        )
    
    # 获取设置向导内容
    try:
        setting_json = crud.review_session_manager.get_setting_json(
            db=db, 
            review_session_id=review_session_id
        )
        
        if setting_json is None:
            setting_json = {}
        
        return BaseResponse(code=0, msg="获取设置向导成功", data=setting_json)
    except Exception as e:
        logger.error(f"获取设置向导失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取设置向导失败"
        )