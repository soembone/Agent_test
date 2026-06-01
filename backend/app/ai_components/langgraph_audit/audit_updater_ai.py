"""
审查更新AI - 负责更新审查计划状态并优化后续步骤
"""
import json
import re
from typing import Dict, List, Any, Optional, Callable
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from app.ai_components.customLLM import get_llm_instance
from app.ai_components.customPrompts import CustomPrompt
from app.ai_components.customUtils import JSONExtractor
from app.ai_components.langgraph_audit.stream_events import StreamEventType, StreamEvent, buffered_stream_callback
from app.schemas.sch_langgraph_audit import AuditWorkflowState
from app.core.config import get_logger, settings

logger = get_logger(__name__)


class AuditUpdaterAI:
    """审查更新AI服务"""
    def __init__(self):
        self.update_llm = get_llm_instance(
            model_name=settings.LLM_MODEL_NAME_FOR_PLANNER, 
            streaming=True
        )

    async def update_audit_plan(self, 
        state: AuditWorkflowState,
        stream_callback: Optional[Callable[[StreamEvent], None]] = None
    ) -> Dict[str, Any]:
        """更新审查计划状态"""
        try:
            # 发送步骤开始事件
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_START, {
                    "step_name": "计划更新",
                    "description": "检查步骤完成状态并更新计划"
                }))
            
            logger.info("正在执行更新节点 (update)")
            audit_plan = state.audit_plan
            current_step_num = state.current_step
            completed_steps = state.completed_steps.copy() if hasattr(state, 'completed_steps') else []
            
            # 首先重置审查计划中所有步骤的完成状态（基于已完成步骤列表）
            if audit_plan and audit_plan.steps:
                for step in audit_plan.steps:
                    step.completed = step.step_number in completed_steps
            
            logger.info(f"更新前状态: 当前步骤 {current_step_num}, 已完成步骤: {completed_steps}")
            
            # 发送进度事件
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                    "message": f"正在评估步骤{current_step_num}的执行效果..."
                }))
            
            # 检查当前步骤是否完成（基于步骤总结的存在性）
            step_summaries = getattr(state, 'step_summaries', {})
            step_completed = current_step_num in step_summaries and step_summaries[current_step_num].strip()
            
            if step_completed:
                # 标记当前步骤为已完成
                if current_step_num not in completed_steps:
                    completed_steps.append(current_step_num)
                
                # 更新当前步骤的完成状态
                if audit_plan and audit_plan.steps:
                    for step in audit_plan.steps:
                        if step.step_number == current_step_num:
                            step.completed = True
                            break
                
                if stream_callback:
                    stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                        "message": f"步骤{current_step_num}已完成，检查剩余步骤..."
                    }))
            else:
                if stream_callback:
                    stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                        "message": f"步骤{current_step_num}未达到完成标准，需要重新执行..."
                    }))
                
                # 步骤未完成，继续执行该步骤
                update_message = AIMessage(
                    content=f"步骤{current_step_num}未达到完成标准，需要重新执行"
                )
                
                if stream_callback:
                    stream_callback(StreamEvent(StreamEventType.STEP_COMPLETE, {
                        "step_name": "计划更新",
                        "summary": f"步骤{current_step_num}需要重新执行",
                        "retry_step": current_step_num
                    }))
                
                return {
                    "audit_plan": audit_plan,
                    "current_step": current_step_num,
                    "completed_steps": completed_steps,
                    "messages": state.messages + [update_message],
                    "next_action": "execute",
                    "is_completed": False
                }
            
            # 检查是否还有未完成的步骤
            remaining_steps = []
            next_step_num = None
            
            if audit_plan and audit_plan.steps:
                for step in audit_plan.steps:
                    if not step.completed:
                        remaining_steps.append(step)
                        if next_step_num is None:
                            next_step_num = step.step_number
            
            # 决定下一步行动
            if remaining_steps and next_step_num:
                if stream_callback:
                    stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                        "message": f"发现剩余 {len(remaining_steps)} 个步骤，准备继续执行步骤{next_step_num}..."
                    }))
                
                update_message = AIMessage(
                    content=f"步骤{current_step_num}已完成，继续执行步骤{next_step_num}"
                )
                
                if stream_callback:
                    stream_callback(StreamEvent(StreamEventType.STEP_COMPLETE, {
                        "step_name": "计划更新",
                        "summary": f"步骤{current_step_num}已完成，继续执行步骤{next_step_num}",
                        "next_step": next_step_num,
                        "remaining_steps": len(remaining_steps)
                    }))
                
                logger.info(f"计划更新完成，继续执行步骤{next_step_num}")
                
                return {
                    "audit_plan": audit_plan,
                    "current_step": next_step_num,
                    "completed_steps": completed_steps,
                    "messages": state.messages + [update_message],
                    "next_action": "execute",
                    "is_completed": False
                }
            else:
                if stream_callback:
                    stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                        "message": "所有步骤已完成，准备生成汇总报告..."
                    }))
                
                final_message = AIMessage(
                    content=f"所有审查步骤已完成，共完成{len(completed_steps)}个步骤"
                )
                
                if stream_callback:
                    stream_callback(StreamEvent(StreamEventType.STEP_COMPLETE, {
                        "step_name": "计划更新",
                        "summary": f"所有审查步骤已完成，共完成{len(completed_steps)}个步骤",
                        "total_completed": len(completed_steps),
                        "all_completed": True
                    }))
                
                logger.info("所有步骤已完成，准备生成汇总报告")
                
                return {
                    "audit_plan": audit_plan,
                    "current_step": current_step_num,
                    "completed_steps": completed_steps,
                    "messages": state.messages + [final_message],
                    "next_action": "summary",
                    "is_completed": True
                }
                
        except Exception as e:
            logger.error(f"更新节点失败：{str(e)}")
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.ERROR, {
                    "error": f"计划更新失败: {str(e)}"
                }))
            error_message = AIMessage(content=f"计划更新失败：{str(e)}")
            return {
                "messages": state.messages + [error_message],
                "next_action": "summary"
            }

