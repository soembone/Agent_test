"""
LangGraph 审查工作流 API 端点
"""
import json
import asyncio
import uuid
from typing import AsyncGenerator, Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db import crud
from app.db.models.user import User
from app.db.models.review_session import ReviewSession
from app.api.v1 import deps
from app.db.db_session import get_db
from app.core.config import get_logger
from app.schemas.sch_base_response import BaseResponse
from app.schemas.sch_langgraph_audit import (
    AuditWorkflowState,
    AuditPlanSchema,
    WorkflowTriggerRequest,
    CheckpointInfoSchema,
    WorkflowHistorySchema,
    WorkflowControlRequest
)

# 导入审查工作流相关组件
from app.ai_components.langgraph_audit.audit_workflow import get_audit_workflow, cleanup_audit_workflow
from app.ai_components.langgraph_audit.checkpoint_manager import checkpoint_manager, create_resumable_thread_id
from app.ai_components.langgraph_audit.stream_events import StreamEvent, StreamEventType

logger = get_logger(__name__)

router = APIRouter()

def extract_workflow_data_from_session(review_session: ReviewSession) -> Dict[str, str]:
    """
    从审查会话对象中提取工作流所需的数据
    """
    # 提取主题
    topic = review_session.review_topic or "数据审查"
    
    # 提取规章制度摘要
    regulations_summary = review_session.regulations_summary_for_prompt or ""
    
    # 提取数据库结构信息
    schema_info = review_session.datasets_schema_for_prompt or ""
    
    # 提取补充信息
    additional_context = review_session.supplementary_infos or ""
    
    # 从设置JSON中提取用户需求
    user_requirements = _extract_user_requirements_from_setting(review_session.setting_json)
    
    return {
        'topic': topic,
        'regulations_summary': regulations_summary,
        'schema_info': schema_info,
        'additional_context': additional_context,
        'user_requirements': user_requirements
    }

def _extract_user_requirements_from_setting(setting_json: Optional[Dict[str, Any]]) -> str:
    """
    从设置JSON中提取用户需求
    """
    if not setting_json:
        return ""
    
    
    requirements_parts = []
    
    # 提取项目名称
    if setting_json.get('project_name'):
        requirements_parts.append(f"项目名称: {setting_json['project_name']}")
    
    # 提取物资类型信息
    if setting_json.get('goods'):
        goods_list = []
        for good in setting_json['goods']:
            goods_name = good.get('name', '')
            goods_category = good.get('category', '')
            goods_list.append(f"{goods_name}(大类:{goods_category})")
        if goods_list:
            requirements_parts.append(f"关注物资类型: {', '.join(goods_list)}")
    
    # 提取重点关注条件
    if setting_json.get('condition'):
        requirements_parts.append(f"重点关注条件: {'; '.join(setting_json['condition'])}")
    
    return "; ".join(requirements_parts)

@router.post("/start/{review_session_id}/", response_class=StreamingResponse)
async def start_audit_workflow(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    request: WorkflowTriggerRequest = WorkflowTriggerRequest(),
    current_user: User = Depends(deps.get_current_active_user),
    background_tasks: BackgroundTasks
):
    """
    启动审查工作流并通过SSE流式传输响应
    
    请求头：
        Authorization: Bearer <access_token>
        Content-Type: application/json
        
    路径参数：
        review_session_id: int - 审查会话ID
        
    请求体：{
        "resume_from_checkpoint": false,      // 是否从检查点恢复
        "checkpoint_id": "string"            // 检查点ID（可选）
    }
    
    响应体：Server-Sent Events流，媒体类型为text/event-stream
        每个事件格式：data: {"type": "event_type", "data": {...}, "timestamp": 1234567890.123}
        
        事件类型包括：
        - step_start: 步骤开始
        - step_progress: 步骤进度  
        - step_complete: 步骤完成
        - ai_thinking: AI思考过程
        - ai_content: AI输出内容
        - tool_call_start: 工具调用开始
        - tool_call_result: 工具调用结果
        - error: 错误信息
        - workflow_complete: 工作流完成
    """
    logger.info(f"收到工作流启动请求: 会话ID={review_session_id}")
    
    # 验证审查会话
    review_session = crud.review_session_manager.get(db, id=review_session_id)
    if not review_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到审查会话")
    
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此审查会话")

    async def event_generator() -> AsyncGenerator[str, None]:
        workflow = None
        try:
            # 从审查会话提取工作流所需数据
            workflow_data = extract_workflow_data_from_session(review_session)
            
            logger.info(f"✅ 从审查会话提取的数据: 主题={workflow_data['topic']}, "
                       f"规章制度{'已设置' if workflow_data['regulations_summary'] else '未设置'}, "
                       f"数据结构{'已设置' if workflow_data['schema_info'] else '未设置'}")
            
            # 获取工作流实例
            workflow = await get_audit_workflow(review_session_id)
            
            # 运行工作流并流式返回结果
            async for stream_event in workflow.run_workflow(
                topic=workflow_data['topic'],
                regulations_summary=workflow_data['regulations_summary'],
                user_requirements=workflow_data['user_requirements'],
                schema_info=workflow_data['schema_info'],
                additional_context=workflow_data['additional_context'],
                resume_from_checkpoint=request.resume_from_checkpoint,
                checkpoint_id=request.checkpoint_id
            ):
                # 转换为SSE格式
                event_dict = {
                    "type": stream_event.event_type.value,
                    "data": stream_event.data,
                    "timestamp": stream_event.timestamp,
                    "thread_id": workflow.thread_id
                }
                yield f"data: {json.dumps(event_dict, ensure_ascii=False)}\n\n"
                
                # 如果是工作流完成事件，保存审查计划到数据库
                if stream_event.event_type == StreamEventType.WORKFLOW_COMPLETE:
                    # 获取最终状态并保存审查计划
                    try:
                        checkpoint_result = await checkpoint_manager.get_latest_checkpoint(workflow.thread_id)
                        if checkpoint_result:
                            final_state, _ = checkpoint_result
                            if final_state.audit_plan:
                                # 保存审查计划到数据库
                                audit_plan_dict = final_state.audit_plan.model_dump()
                                crud.review_session_manager.update(
                                    db, 
                                    db_obj=review_session, 
                                    obj_in={"audit_plan": audit_plan_dict}
                                )
                                logger.info(f"✅ 已保存审查计划到数据库: 会话ID={review_session_id}")
                    except Exception as save_error:
                        logger.error(f"保存审查计划失败: {str(save_error)}")
            
        except Exception as e:
            logger.error(f"审查工作流执行失败: {str(e)}", exc_info=True)
            error_event = {
                "type": "error",
                "data": {"error": f"工作流执行失败: {str(e)}"},
                "timestamp": asyncio.get_event_loop().time(),
                "thread_id": workflow.thread_id if workflow else None
            }
            yield f"data: {json.dumps(error_event)}\n\n"
        finally:
            logger.info(f"审查工作流执行结束: 会话ID={review_session_id}")

    # 设置响应头
    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",  # 禁用Nginx缓冲
    }

    return StreamingResponse(event_generator(), media_type="text/event-stream", headers=headers)

@router.get(
    "/state/{review_session_id}/",
    response_model=BaseResponse[AuditWorkflowState]
)
async def get_workflow_state(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    current_user: User = Depends(deps.get_current_active_user),
):
    """
    获取工作流当前状态（从检查点加载）
    
    请求头：Authorization: Bearer <access_token>
    路径参数：
        review_session_id: int - 审查会话ID
        
    响应体：{
        "code": 0,
        "msg": "工作流状态获取成功",
        "data": {
            "topic": "string",
            "audit_plan": {...},
            "current_step": 1,
            "completed_steps": [1, 2],
            "step_summaries": {"1": "step summary"},
            "progress_percentage": 50.0,
            "is_completed": false,
            "workflow_metadata": {}
        }
    }
    """
    logger.info(f"获取工作流状态请求: 会话ID={review_session_id}")
    
    # 验证审查会话
    review_session = crud.review_session_manager.get(db, id=review_session_id)
    if not review_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到审查会话")
    
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此审查会话")

    try:
        # 从检查点加载状态
        thread_id = create_resumable_thread_id(review_session_id)
        checkpoint_result = await checkpoint_manager.get_latest_checkpoint(thread_id)
        
        if checkpoint_result:
            state, _ = checkpoint_result
            
            # 构建响应数据
            response_data = AuditWorkflowState(
                topic=state.topic,
                regulations_summary=state.regulations_summary,
                user_requirements=state.user_requirements,
                schema_info=state.schema_info,
                additional_context=state.additional_context,
                audit_plan=state.audit_plan,  
                current_step=state.current_step,
                completed_steps=state.completed_steps,
                step_summaries=state.step_summaries,
                next_action=state.next_action,
                is_completed=state.is_completed,
                progress_percentage=state.get_progress_percentage(),
                workflow_metadata=state.workflow_metadata
            )
            
            logger.info(f"✅ 成功从检查点加载工作流状态: 会话ID={review_session_id}")
            return BaseResponse(code=0, msg="工作流状态获取成功", data=response_data)
        
        else:
            # 没有检查点，返回空状态
            logger.info(f"未找到工作流检查点: 会话ID={review_session_id}")
            
            # 从审查会话提取基本信息创建初始状态
            workflow_data = extract_workflow_data_from_session(review_session)
            empty_state = AuditWorkflowState(
                topic=workflow_data['topic'],
                regulations_summary=workflow_data['regulations_summary'],
                user_requirements=workflow_data['user_requirements'],
                schema_info=workflow_data['schema_info'],
                additional_context=workflow_data['additional_context'],
                audit_plan=None,
                current_step=1,
                completed_steps=[],
                step_summaries={},
                next_action="audit_planner",
                is_completed=False,
                progress_percentage=0.0,
                workflow_metadata={}
            )
            
            return BaseResponse(code=0, msg="暂无工作流检查点，返回空状态", data=empty_state)
            
    except Exception as e:
        logger.error(f"获取工作流状态失败: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=f"获取工作流状态失败: {str(e)}"
        )

@router.get(
    "/history/{review_session_id}/",
    response_model=BaseResponse[WorkflowHistorySchema]
)
async def get_workflow_history(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    current_user: User = Depends(deps.get_current_active_user),
    limit: int = 99
):
    """
    获取工作流检查点列表

    请求头：Authorization: Bearer <access_token>
    路径参数：
        review_session_id: int - 审查会话ID
    查询参数：
        limit: int - 返回的检查点数量限制（默认99）
        
    响应体：{
        "code": 0,
        "msg": "工作流历史获取成功",
        "data": {
            "review_session_id": 1,
            "checkpoints": [
                {
                    "checkpoint_id": "string",
                    "thread_id": "string",
                    "created_at": "2025-01-01T00:00:00",
                    "metadata": {...},
                    "state_summary": "string"
                }
            ],
            "total_count": 5
        }
    }
    """
    logger.info(f"获取工作流历史请求: 会话ID={review_session_id}")
    
    # 验证审查会话
    review_session = crud.review_session_manager.get(db, id=review_session_id)
    if not review_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到审查会话")
    
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此审查会话")

    try:
        # 获取工作流实例并查询历史
        workflow = await get_audit_workflow(review_session_id)
        checkpoints = await workflow.get_checkpoint_history(limit)
        
        # 转换为响应格式
        checkpoint_schemas = []
        for checkpoint in checkpoints:
            checkpoint_id = checkpoint.get("config", {}).get("configurable", {}).get("checkpoint_id", "")
            thread_id = checkpoint.get("config", {}).get("configurable", {}).get("thread_id", "")
            created_at = checkpoint.get("created_at")
            metadata = checkpoint.get("metadata", {})
            
            # 生成状态摘要
            step_number = metadata.get('step', metadata.get('current_step', 'unknown'))
            state_summary = f"步骤 {step_number}"
            if metadata.get('step_name'):
                state_summary += f": {metadata['step_name']}"
            elif metadata.get('source'):
                state_summary += f" ({metadata['source']})"
            
            checkpoint_schemas.append(CheckpointInfoSchema(
                checkpoint_id=checkpoint_id or str(uuid.uuid4()),
                thread_id=thread_id,
                created_at=created_at,
                metadata=metadata,
                state_summary=state_summary
            ))
        
        response_data = WorkflowHistorySchema(
            review_session_id=review_session_id,
            checkpoints=checkpoint_schemas,
            total_count=len(checkpoint_schemas)
        )
        
        logger.info(f"✅ 成功获取工作流历史: 会话ID={review_session_id}, 检查点数量={len(checkpoint_schemas)}")
        return BaseResponse(code=0, msg="工作流历史获取成功", data=response_data)
        
    except Exception as e:
        logger.error(f"获取工作流历史失败: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=f"获取工作流历史失败: {str(e)}"
        )

@router.post(
    "/control/{review_session_id}/",
    response_model=BaseResponse[Dict[str, Any]]
)
async def control_workflow(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    request: WorkflowControlRequest,
    current_user: User = Depends(deps.get_current_active_user),
):
    """
    控制工作流执行（清空历史）
    
    请求头：Authorization: Bearer <access_token>
    路径参数：
        review_session_id: int - 审查会话ID
    请求体：{
        "action": "reset",
        "checkpoint_id": "string"  // 可选
    }
    """
    logger.info(f"工作流控制请求: 会话ID={review_session_id}, 操作={request.action}")
    
    # 验证审查会话
    review_session = crud.review_session_manager.get(db, id=review_session_id)
    if not review_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到审查会话")
    
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此审查会话")

    try:
        workflow = await get_audit_workflow(review_session_id)
        
        if request.action == "reset":
            # 删除工作流历史并重新开始
            success = await workflow.delete_workflow_history()
            if success:
                return BaseResponse(code=0, msg="工作流已重置，历史已清除", data={"action": "reset"})
            else:
                return BaseResponse(code=1, msg="重置失败", data={"action": "reset_failed"})

        else:
            # TODO:增加其他操作
            return BaseResponse(code=1, msg=f"操作 '{request.action}' 暂未实现", data={"action": request.action})
            
    except Exception as e:
        logger.error(f"工作流控制失败: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=f"工作流控制失败: {str(e)}"
        )

