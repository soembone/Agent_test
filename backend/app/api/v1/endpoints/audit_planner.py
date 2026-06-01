from typing import Any
import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.ai_components.langgraph_audit.audit_workflow import get_audit_workflow
from app.schemas.sch_base_response import BaseResponse
from app.api.v1 import deps
from app.db.db_session import get_db
from app.db.crud.crud_review_session import review_session_manager
from app.core.config import get_logger

logger = get_logger(__name__)

router = APIRouter()

@router.get("/{review_session_id}", response_model=BaseResponse[dict])
def get_audit_plan(
    review_session_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(deps.get_current_active_user),
) -> Any:
    """
    通过审查会话ID获取当前的审查计划。
    
    Args:
        review_session_id: 审查会话ID
    
    请求头：Authorization: Bearer <access_token>
    
    响应体：{
        "code": 0,
        "msg": "获取审查计划成功",
        "data": {
            "review_session_id": 99,
            "audit_plan": {
                "topic": "化学药剂采购",
                "overview": "审查概述",
                "key_focus_areas": ["重点关注领域"],
                "steps": [...]
            } | null
        }
    }
    """
    try:
        logger.info(f"获取审查会话ID={review_session_id}的审查计划")
        
        # 从数据库获取审查计划
        audit_plan = review_session_manager.get_audit_plan(
            db, 
            review_session_id=review_session_id
        )
        
        if not audit_plan:
            logger.info(f"审查会话ID={review_session_id}暂无审查计划")
            return BaseResponse(
                code=0,
                msg="该审查会话暂无审查计划",
                data={
                    "review_session_id": review_session_id,
                    "audit_plan": None
                }
            )
        
        logger.info(f"成功获取审查会话ID={review_session_id}的审查计划")
        return BaseResponse(
            code=0,
            msg="获取审查计划成功",
            data={
                "review_session_id": review_session_id,
                "audit_plan": audit_plan
            }
        )
        
    except ValueError as e:
        logger.error(f"获取审查计划失败：{str(e)}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"获取审查计划失败：{str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取审查计划失败：{str(e)}"
        )


@router.post("/{review_session_id}/create", response_model=BaseResponse[dict])
async def create_audit_plan(
    review_session_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(deps.get_current_active_user),
) -> Any:
    """
    为指定审查会话创建审查计划（基于LangGraph工作流）。
    从数据库中获取审查会话的相关信息来生成审查计划。
    
    Args:
        review_session_id: 审查会话ID
    
    请求头：Authorization: Bearer <access_token>
    
    响应体：{
        "code": 0,
        "msg": "审查计划创建成功",
        "data": {
            "review_session_id": 123,
            "audit_plan": {...},
            "workflow_state": {...}
        }
    }
    """
    try:
        logger.info(f"为审查会话ID={review_session_id}创建审查计划")
        
        # 从数据库获取审查会话信息
        review_session = review_session_manager.get(db, id=review_session_id)
        if not review_session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"审查会话ID={review_session_id}不存在"
            )
        
        # 从数据库字段获取参数
        topic = review_session.review_topic or review_session.name or "数据审查"
        regulations_summary = review_session.regulations_summary_for_prompt or ""
        schema_info = review_session.datasets_schema_for_prompt or ""
        additional_context = review_session.supplementary_infos or ""
        
        # 从setting_json中提取用户需求
        user_requirements = ""
        if review_session.setting_json:
            setting_data = review_session.setting_json # SQLAlchemy JSON字段会自动反序列化为dict类型
            
            # 构建用户需求描述
            requirements_parts = []
            if setting_data.get('project_name'):
                requirements_parts.append(f"项目名称: {setting_data['project_name']}")
            if setting_data.get('goods'):
                goods_list = []
                for good in setting_data['goods']:
                    goods_name = good.get('name', '')
                    goods_category = good.get('category', '')
                    goods_list.append(f"{goods_name}(大类:{goods_category})")
                if goods_list:
                    requirements_parts.append(f"关注物资类型: {', '.join(goods_list)}")
            if setting_data.get('condition'):
                requirements_parts.append(f"重点关注条件: {'; '.join(setting_data['condition'])}")
            
            user_requirements = "; ".join(requirements_parts)
        
        # 验证必要的参数
        if not regulations_summary and not schema_info:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="审查会话缺少必要的规章制度摘要或数据集结构信息，无法生成审查计划"
            )
        
        # 创建工作流实例
        workflow = await get_audit_workflow(review_session_id)
        
        # 使用工作流创建审查计划
        workflow_result = await workflow.run_planning(
            topic=topic,
            regulations_summary=regulations_summary,
            user_requirements=user_requirements,
            schema_info=schema_info,
            additional_context=additional_context
        )
        
        audit_plan = workflow_result.get("audit_plan")
        if not audit_plan:
            raise ValueError("工作流未能生成审查计划")
        
        logger.info(f"审查计划生成成功，主题：{audit_plan.topic}，包含 {len(audit_plan.steps)} 个步骤")
        
        # 保存到数据库
        review_session_manager.update_audit_plan(
            db, 
            review_session_id=review_session_id, 
            audit_plan=audit_plan.model_dump(mode='json')  
        )
        logger.info(f"审查计划已保存到review_session_id={review_session_id}")

        return BaseResponse(
            code=0,
            msg="审查计划创建成功（基于LangGraph工作流）",
            data={
                "review_session_id": review_session_id,
                "audit_plan": audit_plan.model_dump(), 
                "workflow_state": {
                    "current_step": workflow_result.get("current_step", 1),
                    "completed_steps": workflow_result.get("completed_steps", []),
                    "next_action": workflow_result.get("next_action", "execute")
                }
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建审查计划失败：{str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建审查计划失败：{str(e)}"
        )
    
@router.get("/{review_session_id}/progress", response_model=BaseResponse[dict])
def get_audit_progress(
    review_session_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取审查进度信息。
    Args:
        review_session_id: 审查会话ID
    
    请求头：Authorization: Bearer <access_token>
    
    响应体：{
        "code": 0,
        "msg": "获取审查进度成功",
        "data": {
            "review_session_id": 123,
            "total_steps": 5,
            "completed_steps": 2,
            "progress_percentage": 40.0,
            "current_step": 3,
            "next_step": {...},
            "completed_step_numbers": [1, 2],
            "incomplete_step_numbers": [3, 4, 5]
        }
    }
    """
    try:
        logger.info(f"获取审查会话ID={review_session_id}的进度信息")
        
        # 获取当前审查计划
        audit_plan_dict = review_session_manager.get_audit_plan(
            db, 
            review_session_id=review_session_id
        )
        
        if not audit_plan_dict:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="该审查会话暂无审查计划"
            )
        
        steps = audit_plan_dict.get("steps", [])
        total_steps = len(steps)
        completed_steps = [step for step in steps if step.get("completed", False)]
        completed_count = len(completed_steps)
        
        # 计算进度百分比
        progress_percentage = (completed_count / total_steps * 100) if total_steps > 0 else 0
        
        # 获取已完成和未完成的步骤编号
        completed_step_numbers = [step["step_number"] for step in completed_steps]
        incomplete_step_numbers = [step["step_number"] for step in steps if not step.get("completed", False)]
        
        # 获取下一个未完成的步骤
        next_step = None
        current_step_number = None
        for step in steps:
            if not step.get("completed", False):
                next_step = step
                current_step_number = step["step_number"]
                break
        
        progress_info = {
            "review_session_id": review_session_id,
            "total_steps": total_steps,
            "completed_steps": completed_count,
            "progress_percentage": round(progress_percentage, 1),
            "current_step": current_step_number,
            "next_step": next_step,
            "completed_step_numbers": completed_step_numbers,
            "incomplete_step_numbers": incomplete_step_numbers
        }
        
        logger.info(f"进度信息获取成功：{completed_count}/{total_steps} 步骤已完成")
        return BaseResponse(
            code=0,
            msg="获取审查进度成功",
            data=progress_info
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取审查进度失败：{str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取审查进度失败：{str(e)}"
        )