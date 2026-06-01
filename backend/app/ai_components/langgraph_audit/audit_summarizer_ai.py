"""
审查汇总AI - 负责生成审查汇总报告和最终分析
"""
import json
from typing import Dict, List, Any, Optional, Callable
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from app.ai_components.customLLM import get_llm_instance
from app.ai_components.customPrompts import CustomPrompt
from app.ai_components.langgraph_audit.stream_events import StreamEventType, StreamEvent, buffered_stream_callback
from app.schemas.sch_langgraph_audit import AuditWorkflowState, AuditPlanSchema
from app.core.config import get_logger, settings

logger = get_logger(__name__)


class AuditSummarizerAI:
    """审查汇总AI服务"""
    
    def __init__(self):
        self.summary_llm = get_llm_instance(
            model_name=settings.LLM_MODEL_NAME, 
            streaming=True
        )
    
    async def generate_audit_summary(self, 
        state: AuditWorkflowState,
        stream_callback: Optional[Callable[[StreamEvent], None]] = None
    ) -> Dict[str, Any]:
        """生成审查汇总报告"""
        try:
            # 发送步骤开始事件
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_START, {
                    "step_name": "汇总报告生成",
                    "description": "生成全面的审查汇总报告"
                }))
            
            logger.info("正在执行汇总节点 (summary)")
            
            # 发送进度事件
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                    "message": "正在分析所有执行结果和发现..."
                }))
            
            audit_plan = state.audit_plan
            step_summaries = state.step_summaries
            completed_steps = state.completed_steps
            regulations_summary = state.regulations_summary
            
            # 构建步骤执行概况
            step_execution_summary = self._build_step_execution_summary(
                audit_plan, step_summaries, completed_steps
            )
            
            # 构建汇总提示词
            audit_plan_dict = state.audit_plan.model_dump() if state.audit_plan else {}

            summary_prompt = CustomPrompt.AUDIT_SUMMARY.value.format(
                topic=state.topic,
                audit_plan=json.dumps(audit_plan_dict, ensure_ascii=False, indent=2),
                step_execution_summary=step_execution_summary,
                regulations_summary=state.regulations_summary
            )

            print(f"summary_prompt: {summary_prompt}")

            messages = [
                SystemMessage(content=summary_prompt),
                HumanMessage(content="请生成此次审查的汇总报告。")
            ]
            
            # 发送AI思考事件
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.AI_THINKING, {
                    "content": "正在综合分析所有审查结果，生成汇总报告..."
                }))
            
            # 流式处理汇总响应
            summary_report = ""
            for chunk in self.summary_llm.invoke_with_tools(messages):
                chunk_type = chunk.get("type", "")
                chunk_data = chunk.get("data", "")
                
                if chunk_type == "content" and chunk_data:
                    summary_report += chunk_data
                    
                    # 发送AI汇总内容事件
                    if stream_callback:
                        stream_callback(StreamEvent(StreamEventType.AI_CONTENT, {
                            "type": "content",
                            "content": chunk_data
                        }))
                
                elif chunk_type == "thinking" and chunk_data:
                    # 发送AI思考事件
                    if stream_callback:
                        stream_callback(StreamEvent(StreamEventType.AI_THINKING, {
                            "type": "thinking",
                            "content": chunk_data
                        }))
                
                elif chunk_type == "error":
                    logger.error(f"汇总LLM响应错误：{chunk_data}")
                    if stream_callback:
                        stream_callback(StreamEvent(StreamEventType.ERROR, {
                            "error": f"汇总响应错误: {chunk_data}"
                        }))

            summary_message = AIMessage(
                content=f"审查汇总报告已生成：\n\n{summary_report}"
            )
            
            # 发送步骤完成事件
            if stream_callback:
                progress_percentage = state.get_progress_percentage()
                total_steps = len(audit_plan.steps) if audit_plan else 0
                
                stream_callback(StreamEvent(StreamEventType.STEP_COMPLETE, {
                    "step_name": "汇总报告生成",
                    "summary": "审查汇总报告生成完成",
                    "report_length": len(summary_report),
                    "total_steps": total_steps,
                    "completed_steps": len(completed_steps),
                    "progress_percentage": progress_percentage
                }))
            
            logger.info("审查汇总报告生成完成")
            
            return {
                "messages": state.messages + [summary_message],
                "summary_report": summary_report,
                "is_completed": True,
                "next_action": "end"
            }
            
        except Exception as e:
            logger.error(f"汇总节点失败：{str(e)}")
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.ERROR, {
                    "error": f"汇总报告生成失败: {str(e)}"
                }))
            error_message = AIMessage(content=f"汇总报告生成失败：{str(e)}")
            return {
                "messages": state.messages + [error_message],
                "next_action": "end"
            }
    
    def _build_step_execution_summary(self, 
        audit_plan: Optional[AuditPlanSchema], 
        step_summaries: Dict[int, str], 
        completed_steps: List[int]
    ) -> str:
        """构建步骤执行概况"""
        try:
            summary_parts = []
            
            # 获取审查计划中的步骤
            if not audit_plan or not audit_plan.steps:
                return "暂无审查计划或步骤信息"
            
            # 构建执行概况
            summary_parts.append("## 审查步骤执行概况\n")
            
            for step in audit_plan.steps:
                step_number = step.step_number
                step_title = step.title
                step_description = step.description
                
                # 检查步骤是否完成
                if step_number in completed_steps:
                    # 获取步骤执行概括
                    step_summary = step_summaries.get(step_number, '无执行概括')
                    summary_parts.append(f"### ✅ 步骤{step_number}：{step_title}")
                    summary_parts.append(f"**目标**：{step_description}")
                    summary_parts.append(f"**执行结果**：{step_summary}")
                else:
                    summary_parts.append(f"### ❌ 步骤{step_number}：{step_title}")
                    summary_parts.append(f"**目标**：{step_description}")
                    summary_parts.append("**执行结果**：未完成")
                
                summary_parts.append("")  # 添加空行
            
            # 添加总体统计
            total_steps = len(audit_plan.steps)
            completed_count = len(completed_steps)
            summary_parts.append(f"**总计**：计划{total_steps}个步骤，已完成{completed_count}个步骤")
            
            return "\n".join(summary_parts)
            
        except Exception as e:
            logger.error(f"构建步骤执行概况失败：{str(e)}")
            return f"步骤执行概况构建失败：{str(e)}"
