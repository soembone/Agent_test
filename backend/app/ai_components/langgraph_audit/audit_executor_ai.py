"""
审查执行AI - 负责执行具体的审查步骤和任务
"""
import re
import json
from typing import Dict, List, Any, Optional, Callable, AsyncGenerator
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.messages.tool import ToolCall

from app.ai_components.customLLM import get_llm_instance
from app.ai_components.customPrompts import CustomPrompt
from app.ai_components.customUtils import JSONExtractor
from app.ai_components.mcp_tool_manager import mcp_tool_manager
from app.ai_components.langgraph_audit.stream_events import StreamEventType, StreamEvent, buffered_stream_callback
from app.schemas.sch_langgraph_audit import AuditWorkflowState, AuditPlanStepSchema
from app.core.config import get_logger, settings

logger = get_logger(__name__)


class AuditExecutorAI:
    """审查执行AI服务"""
    
    def __init__(self):
        self.execute_llm = get_llm_instance(
            model_name=settings.LLM_MODEL_NAME, 
            streaming=True
        )
    
    def _build_completed_steps_summary(self, state: AuditWorkflowState) -> str:
        """构建已完成步骤摘要"""
        if not state.step_summaries:
            return "暂无已完成步骤"
        
        summary = "已完成步骤摘要：\n"
        for step_num in sorted(state.step_summaries.keys()):
            if step_num in state.completed_steps:
                summary += f"步骤{step_num}: {state.step_summaries[step_num]}\n\n"
        
        return summary
    
    async def execute_audit_step(self, 
        state: AuditWorkflowState,
        stream_callback: Optional[Callable[[StreamEvent], None]] = None
    ) -> Dict[str, Any]:
        """执行审查步骤"""
        try:
            audit_plan = state.audit_plan
            current_step_num = state.current_step
            
            logger.info(f"当前执行状态: 步骤 {current_step_num}, 已完成步骤: {state.completed_steps}")
            
            if not audit_plan or not audit_plan.steps:
                error_msg = "审查计划不存在或格式错误"
                logger.error(error_msg)
                return {
                    "messages": [AIMessage(content=error_msg)],
                    "next_action": "update"
                }
            
            # 找到当前要执行的步骤
            current_step = None
            for step in audit_plan.steps:
                if step.step_number == current_step_num:
                    current_step = step
                    break
            
            if not current_step:
                error_msg = f"未找到步骤{current_step_num}"
                logger.error(error_msg)
                return {
                    "messages": [AIMessage(content=error_msg)],
                    "next_action": "update"
                }
            
            # 发送步骤开始事件
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_START, {
                    "step_name": f"步骤{current_step_num}: {current_step.title}",
                    "description": current_step.description
                }))
            
            logger.info(f"开始执行步骤{current_step_num}: {current_step.title}")
            
            # 构建已完成步骤摘要
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                    "message": "正在构建已完成步骤摘要..."
                }))
            completed_steps_summary = self._build_completed_steps_summary(state)
            
            # 构建执行提示词
            execute_prompt = CustomPrompt.AUDIT_EXECUTE.value.format(
                topic=state.topic,
                current_step=current_step_num,
                step_title=current_step.title,
                step_description=current_step.description,
                expected_risks=", ".join(current_step.expected_risks),
                audit_directions="\n".join([f"- {d}" for d in current_step.audit_directions]),
                regulations_summary=state.regulations_summary,
                schema_info=state.schema_info,
                completed_steps_summary=completed_steps_summary
            )
            
            # 使用LLM执行审查步骤
            messages = [
                SystemMessage(content=execute_prompt),
                HumanMessage(content=f"请执行步骤{current_step_num}: {current_step.title}")
            ]
            
            # 初始化MCP工具管理器
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                    "message": "正在初始化MCP工具管理器..."
                }))
            # 确保MCP工具管理器已初始化
            if not mcp_tool_manager._initialized:
                await mcp_tool_manager.initialize()
            
            # 执行审查逻辑
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_PROGRESS, {
                    "message": "正在执行审查逻辑..."
                }))
            execution_summary = await self._execute_audit_step(
                messages, current_step, stream_callback, state
            )
            
            # 更新步骤概括
            step_summaries = state.step_summaries.copy() if hasattr(state, 'step_summaries') else {}
            step_summaries[current_step_num] = execution_summary
            
            execution_message = AIMessage(
                content=f"步骤{current_step_num}执行完成：{current_step.title}\n\n"
                       f"执行概括：{execution_summary}"
            )
            
            # 发送步骤完成事件
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.STEP_COMPLETE, {
                    "step_name": f"步骤{current_step_num}: {current_step.title}",
                    "summary": "执行完成",
                    "execution_summary": execution_summary
                }))
            
            logger.info(f"步骤{current_step_num}执行完成")
            
            return {
                "step_summaries": step_summaries,
                "messages": state.messages + [execution_message],
                "next_action": "update"
            }
            
        except Exception as e:
            logger.error(f"执行节点失败：{str(e)}")
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.ERROR, {
                    "error": f"步骤执行失败: {str(e)}"
                }))
            error_message = AIMessage(content=f"步骤执行失败：{str(e)}")
            return {
                "messages": state.messages + [error_message],
                "next_action": "update"
            }
    
    async def _execute_audit_step(self, messages: List, current_step: AuditPlanStepSchema, 
        stream_callback: Optional[Callable[[StreamEvent], None]] = None,
        state: Optional[AuditWorkflowState] = None
    ) -> str:
        """使用MCP工具执行审查步骤 - 返回执行概括"""
        try:
            logger.info(f"开始使用MCP工具执行步骤: {current_step.title}")
            
            # 发送AI思考开始事件
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.AI_THINKING, {
                    "content": f"开始分析步骤: {current_step.title}"
                }))
            
            # 最大工具调用迭代次数
            max_tool_iterations = 5
            tool_iteration = 0
            
            # 消息历史
            langchain_messages = messages.copy()
            
            while tool_iteration < max_tool_iterations:
                tool_iteration += 1
                logger.info(f"开始第 {tool_iteration} 轮执行")
                
                # 调用LLM获取响应
                current_llm_response_text = ""
                llm_had_error = False
                pending_tool_calls = []
                
                try:
                    # 调用LLM获取响应
                    for chunk in self.execute_llm.invoke_with_tools(langchain_messages):
                        chunk_type = chunk.get("type", "")
                        chunk_data = chunk.get("data", "")
                        
                        if chunk_type == "content" and chunk_data:
                            current_llm_response_text += chunk_data
                            
                            # 发送AI内容事件
                            if stream_callback:
                                stream_callback(StreamEvent(StreamEventType.AI_CONTENT, {
                                    "type": "content",
                                    "content": chunk_data
                                }))
                        elif chunk_type == "thinking" and chunk_data:
                            # 发送AI思考事件
                            if stream_callback:
                                stream_callback(StreamEvent(StreamEventType.AI_THINKING, {
                                    "content": chunk_data
                                }))
                        elif chunk_type == "error":
                            logger.error(f"LLM响应错误：{chunk_data}")
                            llm_had_error = True
                            if stream_callback:
                                stream_callback(StreamEvent(StreamEventType.ERROR, {
                                    "error": f"LLM响应错误: {chunk_data}"
                                }))
                    
                    if llm_had_error:
                        logger.error("结束当前迭代")
                        break
                    
                    # 从文本中解析工具调用
                    if not pending_tool_calls:
                        pending_tool_calls = JSONExtractor.extract_tool_calls_from_response(current_llm_response_text)
                    
                    if not pending_tool_calls:
                        logger.info(f"第 {tool_iteration} 轮未检测到工具调用，执行完成")
                        # 如果没有工具调用，保存AI响应并结束迭代
                        ai_message_one_iter = AIMessage(content=current_llm_response_text)
                        langchain_messages.append(ai_message_one_iter)
                        break
                    
                    # 第一步：处理工具调用请求，构建工具调用对象
                    tool_calls: List[ToolCall] = []
                    parsed_tool_calls_for_execution = []  # 用于执行的工具调用信息
                    
                    for i, tool_call in enumerate(pending_tool_calls):
                        # 自定义格式的工具调用
                        tool_call_id = f"call_{tool_iteration}_{i}"
                        tool_name = tool_call.get("tool_name", "unknown")
                        tool_arguments = tool_call.get("arguments", {})
                        
                        tool_calls.append(
                            ToolCall(
                                id=tool_call_id,
                                name=tool_name,
                                args=tool_arguments,
                            )
                        )
                        
                        parsed_tool_calls_for_execution.append({
                            "tool_call_id": tool_call_id,
                            "tool_name": tool_name,
                            "tool_arguments": tool_arguments,
                            "tool_call_thought": tool_call.get("thoughts", "自定义工具调用")
                        })
                    
                    # 创建带工具调用的AI消息
                    ai_message_content = current_llm_response_text
                    if tool_calls:
                        tool_calls_info = []
                        for tool_call in tool_calls:
                            # 确保tool_call是ToolCall对象
                            if hasattr(tool_call, 'id'):
                                tool_info = {
                                    "id": tool_call.id,
                                    "name": tool_call.name,
                                    "arguments": tool_call.args
                                }
                            else:
                                # 如果是字典格式，直接使用
                                tool_info = {
                                    "id": tool_call.get("id", "unknown"),
                                    "name": tool_call.get("name", "unknown"),
                                    "arguments": tool_call.get("arguments", {})
                                }
                            # 使用ensure_ascii=False来保持中文字符
                            tool_calls_info.append(json.dumps(tool_info, ensure_ascii=False, indent=2))
                        
                        ai_message_content += f"\n\n工具调用信息：\n" + "\n".join(tool_calls_info)
                    
                    ai_message_one_iter = AIMessage(
                        content=ai_message_content,
                        tool_calls=tool_calls
                    )
                    langchain_messages.append(ai_message_one_iter)
                    
                    # 第二步：执行工具调用并存储结果
                    tool_call_responses: List[ToolMessage] = []
                    for tool_call_info in parsed_tool_calls_for_execution:
                        tool_call_id = tool_call_info["tool_call_id"]
                        tool_name = tool_call_info["tool_name"]
                        tool_arguments = tool_call_info["tool_arguments"]
                        tool_call_thought = tool_call_info["tool_call_thought"]
                        
                        try:
                            # 发送工具调用开始事件
                            if stream_callback:
                                stream_callback(StreamEvent(StreamEventType.TOOL_CALL_START, {
                                    "tool_name": tool_name,
                                    "arguments": tool_arguments,
                                    "thoughts": tool_call_thought
                                }))
                            
                            # 执行MCP工具调用
                            result = await mcp_tool_manager.call_tool(tool_name, tool_arguments)
                            tool_output_content = json.dumps(result, ensure_ascii=False, indent=2)
                            
                            # 发送工具调用结果事件
                            if stream_callback:
                                stream_callback(StreamEvent(StreamEventType.TOOL_CALL_RESULT, {
                                    "tool_name": tool_name,
                                    "status": "success",
                                    "result": result
                                }))
                            
                        except Exception as e:
                            logger.error(f"工具调用失败: {tool_name}, 错误: {str(e)}")
                            tool_output_content = f"工具调用失败: {str(e)}"
                            
                            # 发送工具调用错误事件
                            if stream_callback:
                                stream_callback(StreamEvent(StreamEventType.TOOL_CALL_RESULT, {
                                    "tool_name": tool_name,
                                    "status": "error",
                                    "result": tool_output_content
                                }))
                        
                        # 将工具调用结果加入历史
                        tool_call_responses.append(
                            ToolMessage(content=tool_output_content, tool_call_id=tool_call_id)
                        )
                    
                    # 将所有工具调用结果添加到消息历史中
                    langchain_messages.extend(tool_call_responses)
                    
                    logger.info(f"第 {tool_iteration} 轮执行完成，执行了 {len(parsed_tool_calls_for_execution)} 个工具调用")
                    
                except Exception as e:
                    logger.error(f"执行迭代 {tool_iteration} 期间出错：{e}", exc_info=True)
                    if stream_callback:
                        stream_callback(StreamEvent(StreamEventType.ERROR, {
                            "error": f"迭代执行失败: {str(e)}"
                        }))
                    break
            
            # 生成执行概括
            execution_summary = await self._perform_structured_analysis(langchain_messages)

            logger.info(f"步骤执行完成，生成概括: {execution_summary}")

            return execution_summary
            
        except Exception as e:
            logger.error(f"执行审查步骤失败：{str(e)}")
            if stream_callback:
                stream_callback(StreamEvent(StreamEventType.ERROR, {
                    "error": f"执行审查步骤失败: {str(e)}"
                }))
            return f"执行失败：{str(e)}"

    async def _perform_structured_analysis(self, message_history: List) -> str:
        """基于消息历史生成执行步骤的简要概括"""
        try:
            # 构建消息历史上下文
            messages_context = ""
            for i, msg in enumerate(message_history):
                if msg.type == "system":
                    messages_context += f"[系统指令]: {msg.content}\n\n"
                elif msg.type == "human":
                    messages_context += f"[人类输入{i}]: {msg.content}\n\n"
                elif msg.type == "ai":
                    messages_context += f"[AI回应{i}]: {msg.content}\n\n"
                elif msg.type == "tool":
                    messages_context += f"[工具结果{i}]: {msg.content}\n\n"
            
            # 构建执行概括提示词
            summary_prompt = f"""
# 任务目标
请基于下面的消息历史，为当前执行的审查步骤生成一个简要的执行概括。

# 消息历史上下文
{messages_context}

# 概括要求
请生成一个简洁明了的执行概括，包含以下内容：
1. **执行的主要操作**: 简述在这个步骤中进行了哪些主要操作（如查询、分析、验证等）
2. **获得的主要结果**: 总结操作产生的关键结果和数据发现

# 输出要求
- 控制在200-300字以内
- 语言简洁专业，重点突出
- 避免重复冗余的内容

请直接输出概括内容，无需其他格式：
"""
            
            # 使用LLM生成执行概括
            summary_messages = [
                SystemMessage(content=summary_prompt)
            ]
            
            logger.info("开始生成执行步骤概括...")
            
            # 调用LLM获取概括结果
            response = await self.execute_llm.ainvoke(summary_messages)
            
            return response
                
        except Exception as e:
            logger.error(f"生成执行概括失败：{str(e)}")
            return f"概括生成失败：{str(e)}"