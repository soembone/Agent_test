# app/api/v1/endpoints/risks.py
from typing import List, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.db import crud
from app.schemas.sch_base_response import BaseResponse, BaseResponseWithCount
from app.schemas.sch_risk import RiskItemSchema, RiskItemCreate, RiskItemUpdate, RiskItemStats
from app.schemas.sch_user import User
from app.api.v1 import deps  
from app.db.db_session import get_db
from app.db.models.review_session import ReviewSession 

router = APIRouter()

def verify_session_ownership_for_risk(db: Session, review_session_id: int, current_user: User) -> ReviewSession:
    """辅助函数，验证用户权限"""
    session = crud.review_session_manager.get(db, id=review_session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"未找到审查会话{review_session_id}")
    if session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="当前用户无权访问此风险点清单")
    return session

@router.post(
    "/", 
    response_model=BaseResponse[RiskItemSchema], 
    status_code=status.HTTP_201_CREATED
)
def create_risk_item_for_session(
    *,
    db: Session = Depends(get_db),
    risk_in: RiskItemCreate, 
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    在指定审查会话中创建一个新的风险点。
        请求头：Authorization: Bearer <access_token>
                Content-Type: application/json
        请求体：{
            "review_session_id": 1,         // 必需，审查会话ID
            "title": "string",              // 必需，风险点标题
            "description": "string",        // 必需，风险点描述
            "status": "待核查",             // 可选，风险状态，默认"待核查"
            "conversation_id": "uuid"       // 可选，关联的对话ID
        }
        响应体：{
            "code": 0,
            "msg": "风险点创建成功",
            "data": {
                "id": 1,
                "title": "string",
                "description": "string",
                "status": "待核查",
                "review_session_id": 1,
                "conversation_id": "uuid",
                "created_at": "2025-05-25T10:00:00",
                "updated_at": "2025-05-25T10:00:00"
            }
        }
    """
    verify_session_ownership_for_risk(db, risk_in.review_session_id, current_user)

    risk_item = crud.risk_item_manager.create_for_review_session(db=db, obj_in=risk_in)
    return BaseResponse(code=0, msg="风险点创建成功", data=risk_item)

@router.get(
    "/", 
    response_model=BaseResponseWithCount[List[RiskItemSchema]],
)
def get_risk_items_by_review_session(
    review_session_id: int,
    db: Session = Depends(get_db),
    page: Optional[int] = Query(None),
    limit: int = 100,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取指定审查会话的所有风险点列表。
        请求头：Authorization: Bearer <access_token>
        查询参数：review_session_id=1   // 必需，审查会话ID
        请求参数：
            page=1&limit=100     // 可选，分页参数（优先）
        响应体：{
            "code": 0,
            "msg": "获取风险点列表成功",
            "count": 10,                   // 总风险点数量
            "data": [
                {
                    "id": 1,
                    "title": "string",
                    "description": "string",
                    "status": "待核查",
                    "review_session_id": 1,
                    "conversation_id": "uuid",
                    "created_at": "2025-05-25T10:00:00",
                    "updated_at": "2025-05-25T10:00:00"
                }
            ]
        }
    """
    verify_session_ownership_for_risk(db, review_session_id, current_user)

    skip = (page - 1) * limit

    risk_items, total_count = crud.risk_item_manager.get_multi_by_review_session_with_count(
        db, review_session_id=review_session_id, skip=skip, limit=limit
    )
    return BaseResponseWithCount(code=0, msg="获取风险点列表成功", count=total_count, data=risk_items)

@router.put(
    "/{risk_item_id}", 
    response_model=BaseResponse[RiskItemSchema]
)
def update_risk_item(
    risk_item_id: int,
    *,
    db: Session = Depends(get_db),
    risk_in: RiskItemUpdate,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    更新指定的风险点信息。
        请求头：Authorization: Bearer <access_token>
                Content-Type: application/json
        路径参数：risk_item_id=1         // 必需，风险点ID
        请求体：{
            "title": "string",          // 可选，风险点标题
            "description": "string",    // 可选，风险点描述
            "status": "已核查",         // 可选，风险状态（待核查/已核查/误报）
            "conversation_id": "uuid"   // 可选，关联的对话ID
            ...
        }
        响应体：{
            "code": 0,
            "msg": "更新成功",
            "data": {
                "id": 1,
                "title": "string",
                "description": "string",
                "status": "已核查",
                "review_session_id": 1,
                "conversation_id": "uuid",
                "created_at": "2025-05-25T10:00:00",
                "updated_at": "2025-05-25T10:30:00"
            }
        }
    """
    db_risk_item = crud.risk_item_manager.get(db=db, id=risk_item_id)
    if not db_risk_item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到风险点")
    
    verify_session_ownership_for_risk(db, db_risk_item.review_session_id, current_user)

    updated_risk_item = crud.risk_item_manager.update(db=db, db_obj=db_risk_item, obj_in=risk_in)
    return BaseResponse(code=0, msg="更新成功", data=updated_risk_item)

@router.delete(
    "/{risk_item_id}", 
    response_model=BaseResponse[dict]
) 
def delete_risk_item(
    risk_item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    删除指定的风险点。
        请求头：Authorization: Bearer <access_token>
        路径参数：risk_item_id=1         // 必需，风险点ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "删除成功",
            "data": {
                "deleted_id": 1
            }
        }
    """
    db_risk_item = crud.risk_item_manager.get(db=db, id=risk_item_id) 
    if not db_risk_item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到风险点")
    
    verify_session_ownership_for_risk(db, db_risk_item.review_session_id, current_user)

    crud.risk_item_manager.remove(db=db, id=risk_item_id)
    return BaseResponse(code=0, msg="删除成功", data={"deleted_id": risk_item_id})

@router.get(
    "/stats", 
    response_model=BaseResponse[RiskItemStats],
)
def get_risk_items_stats(
    review_session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取指定审查会话的风险点统计信息。
        请求头：Authorization: Bearer <access_token>
        查询参数：review_session_id=1   // 必需，审查会话ID
        请求参数：无
        响应体：{
            "code": 0,
            "msg": "获取风险点统计信息成功",
            "data": {
                "total_count": 25,              // 总风险点数量
                "pending_count": 10,            // 待核查数量
                "verified_count": 12,           // 已核查数量  
                "rejected_count": 3,            // 误报数量
            }
        }
    """
    verify_session_ownership_for_risk(db, review_session_id, current_user)

    stats = crud.risk_item_manager.get_stats_by_review_session(
        db, review_session_id=review_session_id
    )
    return BaseResponse(code=0, msg="获取风险点统计信息成功", data=stats)