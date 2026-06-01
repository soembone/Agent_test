"""
审查工作流 - 基于LangGraph的审查流程管理
"""
import asyncio
from typing import Dict, Any, Optional, AsyncGenerator, Callable, List
from langgraph.graph import StateGraph, END
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from app.schemas.sch_langgraph_audit import AuditWorkflowState
from app.ai_components.langgraph_audit.audit_planner_ai import AuditPlannerAI
from app.ai_components.langgraph_audit.audit_executor_ai import AuditExecutorAI
from app.ai_components.langgraph_audit.audit_updater_ai import AuditUpdaterAI
from app.ai_components.langgraph_audit.audit_summarizer_ai import AuditSummarizerAI
from app.ai_components.langgraph_audit.stream_events import StreamEventType, StreamEvent, buffered_stream_callback
from app.ai_components.langgraph_audit.checkpoint_manager import checkpoint_manager, create_resumable_thread_id
from app.ai_components.mcp_tool_manager import mcp_tool_manager

from app.core.config import get_logger

logger = get_logger(__name__)

class AuditWorkflow:
    """审查工作流管理器"""
    
    def __init__(self, review_session_id: int):
        self.review_session_id = review_session_id
        self.thread_id = create_resumable_thread_id(review_session_id)
        
        self.planner = AuditPlannerAI()
        self.executor = AuditExecutorAI()
        self.updater = AuditUpdaterAI()
        self.summarizer = AuditSummarizerAI()
        
        self.graph = None
        
        self.stream_callback: Optional[Callable[[StreamEvent], None]] = buffered_stream_callback
    
    def _build_workflow(self):
        """构建审查工作流图"""
        workflow = StateGraph(AuditWorkflowState)
        
        # 添加节点
        workflow.add_node("audit_planner", self._audit_planner_node)
        workflow.add_node("execute", self._execute_node)
        workflow.add_node("update", self._update_node)
        workflow.add_node("summary", self._summary_node)
        
        # 设置入口点
        workflow.set_entry_point("audit_planner")

        # 添加边
        workflow.add_edge("audit_planner", "execute")
        workflow.add_edge("execute", "update")
        
        # 添加条件边
        workflow.add_conditional_edges(
            "update",
            self._should_continue_or_summary,
            {
                "continue": "execute",
                "summary": "summary"
            }
        )
        
        workflow.add_edge("summary", END)
        
        # 配置检查点存储
        checkpointer = checkpoint_manager.get_saver()
        logger.info("工作流检查点配置已启用")
            
        return workflow.compile(
            checkpointer=checkpointer,
        )
    
    async def _audit_planner_node(self, state: AuditWorkflowState) -> Dict[str, Any]:
        """审查计划节点"""
        try:
            # 检查是否已存在审查计划
            if state.audit_plan:
                logger.info("发现现有审查计划，跳过计划生成步骤")
                
                # 发送使用现有计划事件
                if self.stream_callback:
                    self.stream_callback(StreamEvent(StreamEventType.STEP_START, {
                        "step_name": "使用现有审查计划",
                        "description": "发现现有审查计划，直接进入执行阶段"
                    }))
                
                # 从现有计划中获取信息
                plan_message = AIMessage(
                    content=f"使用现有审查计划：{state.audit_plan.topic}\n\n"
                           f"计划概述：{state.audit_plan.overview}\n\n"
                           f"包含 {len(state.audit_plan.steps)} 个审查步骤"
                )
                
                # 发送步骤完成事件
                if self.stream_callback:
                    self.stream_callback(StreamEvent(StreamEventType.STEP_COMPLETE, {
                        "step_name": "使用现有审查计划",
                        "summary": f"成功加载包含 {len(state.audit_plan.steps)} 个步骤的现有审查计划",
                        "steps_count": len(state.audit_plan.steps),
                        "focus_areas": len(state.audit_plan.key_focus_areas)
                    }))
                
                result = {
                    "audit_plan": state.audit_plan,
                    "messages": state.messages + [plan_message],
                    "next_action": "execute"
                }
                
                return result
            
            # 生成新计划
            if self.stream_callback:
                self.stream_callback(StreamEvent(StreamEventType.STEP_START, {
                    "step_name": "审查计划生成",
                    "description": "基于用户需求和数据库信息生成详细的审查计划"
                }))
                
            logger.info("正在执行计划节点 (audit_planner)")
            
            # 创建审查计划
            audit_plan = await self.planner.create_audit_plan(
                topic=state.topic,
                regulations_summary=state.regulations_summary,
                user_requirements=state.user_requirements,
                schema_info=state.schema_info,
                additional_context=state.additional_context
            )
            
            plan_message = AIMessage(
                content=f"审查计划已生成：{audit_plan.topic}\n\n"
                       f"计划概述：{audit_plan.overview}\n\n"
                       f"包含 {len(audit_plan.steps)} 个审查步骤"
            )
            
            # 发送步骤完成事件
            if self.stream_callback:
                self.stream_callback(StreamEvent(StreamEventType.STEP_COMPLETE, {
                    "step_name": "审查计划生成",
                    "summary": f"成功生成包含 {len(audit_plan.steps)} 个步骤的审查计划",
                    "steps_count": len(audit_plan.steps),
                    "focus_areas": len(audit_plan.key_focus_areas)
                }))
            
            logger.info(f"计划生成完成：{len(audit_plan.steps)} 个步骤")
            
            result = {
                "audit_plan": audit_plan,
                "messages": state.messages + [plan_message],
                "next_action": "execute"
            }
            
            return result
            
        except Exception as e:
            logger.error(f"计划节点失败：{str(e)}")
            if self.stream_callback:
                self.stream_callback(StreamEvent(StreamEventType.ERROR, {
                    "error": f"审查计划生成失败: {str(e)}"
                }))
            error_message = AIMessage(content=f"审查计划生成失败：{str(e)}")
            
            return {
                "messages": state.messages + [error_message],
                "next_action": "execute"
            }
    
    async def _execute_node(self, state: AuditWorkflowState) -> Dict[str, Any]:
        """执行节点"""
        try:
            result = await self.executor.execute_audit_step(state, self.stream_callback)
            return result
        except Exception as e:
            logger.error(f"执行节点失败：{str(e)}")
            raise
    
    async def _update_node(self, state: AuditWorkflowState) -> Dict[str, Any]:
        """更新节点"""
        try:
            result = await self.updater.update_audit_plan(state, self.stream_callback)
            return result
        except Exception as e:
            logger.error(f"更新节点失败：{str(e)}")
            raise
    
    async def _summary_node(self, state: AuditWorkflowState) -> Dict[str, Any]:
        """汇总节点"""
        try:
            result = await self.summarizer.generate_audit_summary(state, self.stream_callback)
            return result
        except Exception as e:
            logger.error(f"汇总节点失败：{str(e)}")
            raise
    
    def _should_continue_or_summary(self, state: AuditWorkflowState) -> str:
        """判断继续执行或进入汇总阶段"""
        logger.info("正在执行条件判断节点 (should_continue_or_summary)")
        if state.is_completed or state.next_action == "summary":
            logger.info("条件判断结果: 进入汇总阶段")
            return "summary"
        logger.info("条件判断结果: 继续执行下一步骤")
        return "continue"
    
    async def run_planning(self, 
        topic: str,
        regulations_summary: str = "",
        user_requirements: str = "",
        schema_info: str = "",
        additional_context: str = ""
    ) -> Dict[str, Any]:
        """仅运行计划阶段，并通过工作流自动保存检查点"""
        try:
            logger.info(f"开始运行审查计划阶段: {topic}")
            
            # 确保工作流已初始化
            await self.initialize()
            
            # 创建初始状态
            initial_state = AuditWorkflowState(
                topic=topic,
                regulations_summary=regulations_summary,
                user_requirements=user_requirements,
                schema_info=schema_info,
                additional_context=additional_context
            )
            
            # 构建只包含计划节点的临时工作流
            planning_workflow = StateGraph(AuditWorkflowState)
            planning_workflow.add_node("audit_planner", self._audit_planner_node)
            planning_workflow.set_entry_point("audit_planner")
            planning_workflow.add_edge("audit_planner", END)
            
            # 配置检查点存储并编译工作流
            checkpointer = checkpoint_manager.get_saver()
            compiled_planning_workflow = planning_workflow.compile(checkpointer=checkpointer)
            
            # 执行工作流，这会自动保存检查点
            config = checkpoint_manager.generate_config_for_thread(self.thread_id)
            final_state = await compiled_planning_workflow.ainvoke(initial_state, config=config)
            
            result = {
                "audit_plan": final_state.get("audit_plan"),
                "messages": final_state.get("messages", []),
                "next_action": final_state.get("next_action", "execute"),
                "current_step": final_state.get("current_step", 1),
                "completed_steps": final_state.get("completed_steps", [])
            }
            
            logger.info("审查计划阶段完成，状态已自动保存到检查点")
            return result
            
        except Exception as e:
            logger.error(f"运行计划阶段失败：{str(e)}")
            return {"error": str(e)}
    
    async def run_workflow(self, 
        topic: str,
        regulations_summary: str = "",
        user_requirements: str = "",
        schema_info: str = "",
        additional_context: str = "",
        resume_from_checkpoint: bool = False,
        checkpoint_id: Optional[str] = None
    ) -> AsyncGenerator[StreamEvent, None]:
        """运行带有检查点支持的流式工作流"""
        try:
            # 确保工作流已初始化
            await self.initialize()

            logger.info(f"🚀 开始运行流式带检查点的审查工作流: {topic} (线程: {self.thread_id})")
            
            # 创建流事件队列来收集来自节点的事件
            event_queue = asyncio.Queue()
            
            # 设置流式回调来收集事件
            def queue_callback(event: StreamEvent):
                """将事件放入队列的回调函数"""
                try:
                    # 将事件放入队列（非阻塞）
                    asyncio.create_task(event_queue.put(event))
                except Exception as e:
                    logger.error(f"将事件放入队列失败: {str(e)}")
            
            self.stream_callback = queue_callback
            
            # 发送工作流开始事件
            start_event = StreamEvent(StreamEventType.STEP_START, {
                "step_name": "审查工作流启动",
                "description": f"开始执行{topic}的智能审查工作流",
                "thread_id": self.thread_id
            })
            yield start_event
            
            # 尝试从检查点恢复
            initial_state = None
            config = checkpoint_manager.generate_config_for_thread(self.thread_id)
            
            if resume_from_checkpoint:
                resumed_state = await self.resume_from_checkpoint(checkpoint_id)
                if resumed_state:
                    logger.info("✅ 从检查点恢复工作流")
                    initial_state = resumed_state
                    
                    # 使用恢复的状态更新config
                    if checkpoint_id:
                        config["configurable"]["checkpoint_id"] = checkpoint_id
                    
                    resume_event = StreamEvent(StreamEventType.STEP_COMPLETE, {
                        "step_name": "从检查点恢复",
                        "summary": f"成功从检查点恢复工作流状态",
                        "thread_id": self.thread_id
                    })
                    yield resume_event
                else:
                    logger.warning("⚠️ 检查点恢复失败，从头开始执行")
            
            # 如果没有恢复状态，则创建初始状态
            if not initial_state:
                initial_state = AuditWorkflowState(
                    topic=topic,
                    regulations_summary=regulations_summary,
                    user_requirements=user_requirements,
                    schema_info=schema_info,
                    additional_context=additional_context
                )
            
            # 创建一个任务来运行工作流
            async def run_graph_task():
                """运行图形工作流的任务"""
                try:
                    async for event in self.graph.astream(
                        initial_state, 
                        config,
                        stream_mode="updates"  # 使用updates模式获取节点更新
                    ):
                        if isinstance(event, dict):
                            # 解析LangGraph的事件并转换为自定义事件
                            for node_name, node_output in event.items():
                                if node_name != "__end__":
                                    # 创建步骤进度事件
                                    progress_event = StreamEvent(StreamEventType.STEP_PROGRESS, {
                                        "node_name": node_name,
                                        "output": str(node_output) if node_output is not None else "",
                                        "thread_id": self.thread_id
                                    })
                                    await event_queue.put(progress_event)
                    
                    # 图形执行完成，发送一个特殊的结束事件
                    await event_queue.put(StreamEvent(StreamEventType.WORKFLOW_COMPLETE, {
                        "summary": f"{topic}审查工作流执行完成",
                        "thread_id": self.thread_id
                    }))
                    
                except Exception as e:
                    logger.error(f"图形工作流执行失败：{str(e)}")
                    await event_queue.put(StreamEvent(StreamEventType.ERROR, {
                        "error": f"工作流执行失败: {str(e)}",
                        "thread_id": self.thread_id
                    }))
                finally:
                    # 发送结束标记
                    await event_queue.put(None)
            
            # 启动工作流任务
            graph_task = asyncio.create_task(run_graph_task())
            
            # 持续从队列中获取事件并yield
            while True:
                try:
                    # 等待事件，设置超时避免无限等待
                    event = await asyncio.wait_for(event_queue.get(), timeout=1.0)
                    
                    if event is None:
                        # 收到结束标记
                        break
                    
                    yield event
                    
                except asyncio.TimeoutError:
                    # 检查图形任务是否还在运行
                    if graph_task.done():
                        # 图形任务已完成，检查是否还有剩余事件
                        try:
                            while True:
                                event = event_queue.get_nowait()
                                if event is None:
                                    break
                                yield event
                        except asyncio.QueueEmpty:
                            pass
                        break
                    # 继续等待
                    continue
                except Exception as e:
                    logger.error(f"处理流事件时出错: {str(e)}")
                    break
            
            # 等待图形任务完成
            await graph_task
            
            logger.info("✅ 流式带检查点的审查工作流完成")
            
        except Exception as e:
            logger.error(f"运行流式带检查点的工作流失败：{str(e)}")
            error_event = StreamEvent(StreamEventType.ERROR, {
                "error": f"工作流执行失败: {str(e)}",
                "thread_id": self.thread_id
            })
            yield error_event
    
    async def resume_from_checkpoint(self, checkpoint_id: Optional[str] = None) -> Optional[AuditWorkflowState]:
        """从检查点恢复工作流状态"""
        try:
            result = await checkpoint_manager.get_latest_checkpoint(self.thread_id)
            if result:
                state, _ = result
                logger.info(f"✅ 从检查点恢复工作流: {self.thread_id}")
                return state
            return None
        except Exception as e:
            logger.error(f"从检查点恢复失败: {str(e)}")
            return None
    
    async def get_checkpoint_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取检查点历史"""
        return await checkpoint_manager.list_workflow_checkpoints(self.thread_id, limit)
    
    async def delete_workflow_history(self) -> bool:
        """删除工作流历史"""
        return await checkpoint_manager.delete_workflow_checkpoints(self.thread_id)

    async def initialize(self):
        """异步初始化工作流"""
        if self.graph is None:
            await checkpoint_manager.initialize()
            await mcp_tool_manager.initialize()

            self.graph = self._build_workflow()
            
            logger.info(f"✅ 审查工作流初始化完成 (review_session_id: {self.review_session_id})")

# 全局工作流实例缓存
_workflow_instances: Dict[int, AuditWorkflow] = {}
_workflow_lock = asyncio.Lock()

async def get_audit_workflow(review_session_id: int) -> AuditWorkflow:
    """获取或创建审查工作流实例"""
    async with _workflow_lock:
        if review_session_id not in _workflow_instances:
            workflow = AuditWorkflow(review_session_id)
            await workflow.initialize()
            _workflow_instances[review_session_id] = workflow
            logger.info(f"✅ 为审查会话 {review_session_id} 创建了新的工作流实例")
        
        return _workflow_instances[review_session_id]

async def cleanup_audit_workflow(review_session_id: int):
    """清理工作流实例"""
    async with _workflow_lock:
        if review_session_id in _workflow_instances:
            del _workflow_instances[review_session_id]
            logger.info(f"🧹 清理了审查会话 {review_session_id} 的工作流实例")




