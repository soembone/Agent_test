import asyncio
import json
import re
import uuid
from typing import List, Optional, Dict, AsyncGenerator, Any, Tuple
import concurrent.futures
from itertools import count

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_core.messages.tool import ToolCall
from mcp import ClientSession
from mcp.client.sse import sse_client
from contextlib import AsyncExitStack
from sqlalchemy.orm import Session as SQLAlchemySession

import os
import sys
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir)) 
sys.path.insert(0, project_root)

from app.ai_components.customLLM import SiliconFlowLLM, get_llm_instance 
from app.ai_components.mcp_tool_manager import mcp_tool_manager
from app.core.config import settings, get_logger
from app.db.crud.crud_chat_message import chat_message_manager
from app.db.crud.crud_conversation import conversation_manager
from app.db.crud.crud_review_session import review_session_manager
from app.db.crud.crud_risk_item import risk_item_manager
from app.db.models.conversation import ChatMessage, MessageSenderType
from app.schemas.sch_conversation import ChatMessageCreate
from app.schemas.sch_risk import RiskItemCreate

logger = get_logger(__name__)

class MCPClientService:
    def __init__(self):
        self.server_urls = settings.MCP_SERVER_URLS.split(',') if settings.MCP_SERVER_URLS else []
        self.max_tool_iterations = settings.MAX_TOOL_ITERATIONS
        
        self.sessions: Dict[str, ClientSession] = {}
        self.tool_registry: Dict[str, Tuple[str, str, Dict]] = {}
        self.exit_stacks: Dict[str, AsyncExitStack] = {}
        self._initialized = False
        
        # 初始化LLM时传入工具列表
        self.llm = get_llm_instance(tools=[])
        self._update_llm_tools()

    def _convert_mcp_tools_to_llm_format(self) -> List[Dict[str, Any]]:
        """将MCP工具注册表转换为LLM工具格式"""
        llm_tools = []
        for tool_name, (_, description, input_schema) in self.tool_registry.items():
            llm_tool = {
                "name": tool_name,
                "description": description,
                "inputSchema": input_schema
            }
            llm_tools.append(llm_tool)
        return llm_tools

    def _update_llm_tools(self):
        """更新LLM的工具列表"""
        llm_tools = self._convert_mcp_tools_to_llm_format()
        self.llm.available_tools = llm_tools

    async def initialize(self):
        if self._initialized:
            return

        for i, server_url in enumerate(self.server_urls):
            server_id = f"mcp_server_{i}"
            logger.info(f"尝试连接到 MCP 服务器 {server_id}，地址：{server_url}")
            should_cleanup_stack_locally = False
            try:
                self.exit_stacks[server_id] = AsyncExitStack()
                should_cleanup_stack_locally = True
                    
                streams_context = sse_client(url=server_url) 
                read_stream, write_stream = await self.exit_stacks[server_id].enter_async_context(streams_context)

                session_context = ClientSession(read_stream, write_stream)
                session = await self.exit_stacks[server_id].enter_async_context(session_context)
             
                await asyncio.wait_for(session.initialize(), timeout=10)
                self.sessions[server_id] = session
                logger.info(f"成功连接并初始化 MCP 会话：{server_id}，地址：{server_url}")

                response = await session.list_tools()
                # logger.info(f"{response}")
                for tool in response.tools:
                    original_tool_name = tool.name 
                    
                    if original_tool_name in self.tool_registry:
                        existing_server_id, _, _ = self.tool_registry[original_tool_name]
                        logger.error(
                            f"发现重复的工具名称 '{original_tool_name}'。"
                            f"来自服务器 '{server_id}' (地址: {server_url}) 的工具将被忽略。"
                            f"现有工具 '{original_tool_name}' 已从服务器 '{existing_server_id}' 注册。"
                        )
                        continue

                    self.tool_registry[original_tool_name] = (
                        server_id, 
                        tool.description,
                        tool.inputSchema if hasattr(tool, 'inputSchema') else {} 
                    )
                    logger.info(f"注册工具：'{original_tool_name}'，来自 {server_id} (地址：{server_url})")
                should_cleanup_stack_locally = False 
            except asyncio.TimeoutError:
                logger.error(f"初始化 MCP 会话超时：{server_id}，地址：{server_url}")
            except ConnectionRefusedError: 
                logger.error(f"MCP 服务器连接被拒绝：{server_id}，地址：{server_url}")
            except Exception as e:
                logger.error(f"连接或初始化 MCP 服务器失败：{server_id}，地址：{server_url}，错误：{e}", exc_info=False)
            finally:
                if should_cleanup_stack_locally and server_id in self.exit_stacks:
                    logger.warning(f"由于初始化失败，正在清理 MCP 服务器 {server_id} 的资源")
                    try:
                        await self.exit_stacks[server_id].aclose()
                    except Exception as e_close:
                        logger.error(f"清理 {server_id} 的 exit_stack 时出错：{e_close}")
                    del self.exit_stacks[server_id]

        self._update_llm_tools()
        if not self.tool_registry and self.server_urls:
            logger.warning("未从任何 MCP 服务器注册工具。依赖工具的操作可能会失败。")
        elif not self.server_urls:
            logger.info("未配置 MCP 服务器 URL。通过 MCP 的工具功能将不可用。")
        self._initialized = True

    async def acleanup(self):
        logger.info("正在清理 MCPClientService 资源...")
        for server_id, stack in list(self.exit_stacks.items()):
            try:
                logger.info(f"正在关闭 MCP 服务器 {server_id} 的资源...")
                await stack.aclose()
                logger.info(f"成功关闭 MCP 服务器 {server_id} 的资源")
            except RuntimeError as e:
                if "cancel scope" in str(e):
                    logger.warning(f"MCP 服务器 {server_id} 清理时遇到异步上下文管理器问题：{e}")
                    # 这是已知的 SSE 客户端问题，不需要中断清理过程
                else:
                    logger.error(f"清理 MCP 服务器 {server_id} 资源时出现运行时错误：{e}", exc_info=True)
            except Exception as e:
                logger.error(f"清理 MCP 服务器 {server_id} 资源时出错：{e}", exc_info=True)
                # 即使清理失败，也要继续清理其他资源
            finally:
                # 确保从字典中删除
                if server_id in self.exit_stacks: 
                    del self.exit_stacks[server_id]
                if server_id in self.sessions: 
                    del self.sessions[server_id]
        
        self.sessions.clear()
        self.tool_registry.clear()
        self.exit_stacks.clear()
        self._initialized = False
        logger.info("MCPClientService 清理过程完成")

    def get_mcp_tools_description(self) -> str:
        if not self.tool_registry:
            return "通过 MCP 无可用的外部工具。"
        
        descriptions = []
        for tool_name, (_, description, params_schema) in self.tool_registry.items():
            desc_str = f"工具名称: {tool_name}\n描述: {description}\n所需参数: {json.dumps(params_schema, ensure_ascii=False)}"
            descriptions.append(desc_str)
        return "\n\n".join(descriptions)

    def _parse_llm_tool_calls(self, llm_response_text: str) -> List[Dict[str, Any]]:
        """自定义toolcalls解析器，处理 MCP 工具调用"""
        parsed_tool_calls = []
        json_block_matches = re.findall(r"```json\s*(\{[\s\S]*?\})\s*```", llm_response_text, re.DOTALL)
        
        if not json_block_matches:
            return parsed_tool_calls

        for block_str in json_block_matches:
            try:
                data = json.loads(block_str)
                if "tool_calls" in data and isinstance(data["tool_calls"], list):
                    for call_request in data["tool_calls"]:
                        if isinstance(call_request, dict) and "name" in call_request and "arguments" in call_request and "thoughts" in call_request:
                            tool_call_id = f"mcpcall_{uuid.uuid4().hex[:12]}"
                            parsed_tool_calls.append({
                                "id": tool_call_id,
                                "tool_name": call_request["name"], 
                                "arguments": call_request["arguments"],
                                "thoughts": call_request["thoughts"]
                            })
                        else:
                            logger.warning(f"JSON 块中的工具调用项格式错误：{call_request}")
            except json.JSONDecodeError:
                logger.warning(f"解析工具调用的 JSON 块失败：{block_str[:100]}...")
        return parsed_tool_calls

    async def _execute_mcp_tool_call(self, tool_call_id: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        tool_info = self.tool_registry.get(tool_name)
        if not tool_info:
            logger.error(f"在 MCP 工具注册表中未找到工具 '{tool_name}'")
            return {"tool_call_id": tool_call_id, "tool_name": tool_name, "status": "error", "output": f"未找到工具 '{tool_name}'"}

        server_id, _, _= tool_info
        max_retries = 3
        for retry in range(max_retries):
            session = self.sessions.get(server_id) 

            if not session:
                logger.warning(f"工具 '{tool_name}' 的服务器 '{server_id}' 的 MCP 会话未找到（尝试 {retry + 1}）")
                if retry < max_retries - 1:
                    logger.info(f"由于缺少会话，尝试重新连接服务器 '{server_id}'")
                    try:
                        await self._reconnect_server(server_id)
                        session = self.sessions.get(server_id) 
                        if session:
                            logger.info(f"成功重新连接到服务器 '{server_id}'。重试工具调用")
                        else:
                            logger.error(f"尝试重新连接服务器 '{server_id}' 后仍无会话")
                            continue 
                    except Exception as reconnect_error:
                        logger.error(f"重新连接到服务器 '{server_id}' 失败：{reconnect_error}", exc_info=True)
                        continue 
                else: 
                    logger.error(f"经过所有重试后，工具 '{tool_name}' 的服务器 '{server_id}' 的 MCP 会话仍然不可用")
                    return {"tool_call_id": tool_call_id, "tool_name": tool_name, "status": "error", "output": f"重试后 {server_id} 的会话仍不可用"}

            if not session: 
                if retry == max_retries - 1: 
                    return {"tool_call_id": tool_call_id, "tool_name": tool_name, "status": "error", "output": f"无法获取 {server_id} 的会话来执行 {tool_name}"}
                logger.warning(f"在第 {retry + 1} 次尝试工具调用前，{server_id} 的会话为 None。继续下一次重试")
                continue

            try:
                logger.info(f"在服务器 '{server_id}' 上执行 MCP 工具 '{tool_name}'，参数：{arguments}（尝试 {retry + 1}）")
                
                if not await self._check_connection_health(server_id):
                    logger.warning(f"服务器 '{server_id}' 的连接健康检查失败，尝试重新连接")
                    raise Exception("连接健康检查失败")
            
                tool_result = await session.call_tool(name=tool_name, arguments=arguments) 

                output_content_parts = []
                if hasattr(tool_result, 'content') and tool_result.content:
                    for item in tool_result.content:
                        output_content_parts.append(item.text)
                
                final_output_str = "".join(output_content_parts)
                
                # 使用 mcp_tool_manager 处理响应格式
                formatted_output = mcp_tool_manager._process_mcp_response(final_output_str, tool_name)
                
                if tool_result.isError and not formatted_output: 
                    formatted_output = f"工具 '{tool_name}' 报告了一个错误"
                elif tool_result.isError: 
                    formatted_output = f"工具错误：{formatted_output}"

                logger.info(f"MCP 工具 '{tool_name}' 执行尝试 {retry + 1} 完成。错误状态：{tool_result.isError}。结果：{formatted_output[:200]}...")
                return {"tool_call_id": tool_call_id, "tool_name": tool_name, "status": "success" if not tool_result.isError else "error", "output": formatted_output}
                
            except Exception as e:
                error_message = str(e)
                is_connection_error = any(error_type in error_message for error_type in [
                    "ClosedResourceError", 
                    "ConnectionError", 
                    "ConnectionResetError",
                    "BrokenPipeError",
                    "TimeoutError",
                    "连接健康检查失败"
                ])
                
                if is_connection_error and retry < max_retries - 1:
                    logger.warning(f"工具 '{tool_name}' 连接错误（尝试 {retry + 1}/{max_retries}）：{error_message}")
                    logger.warning(f"尝试重新连接服务器 '{server_id}'")
                    try:
                        await self._reconnect_server(server_id)
                        await asyncio.sleep(0.5)
                        logger.info(f"服务器 '{server_id}' 重新连接尝试完成。将重试工具调用")
                        continue
                    except Exception as reconnect_error:
                        logger.error(f"重试期间重新连接到服务器 '{server_id}' 失败：{reconnect_error}", exc_info=True)
                        if retry == max_retries - 1:
                            return {"tool_call_id": tool_call_id, "tool_name": tool_name, "status": "error", "output": f"经过 {max_retries} 次尝试后连接失败：{str(e)}"}
                        continue
                else:
                    logger.error(f"在服务器 '{server_id}' 上执行 MCP 工具 '{tool_name}' 时出错（尝试 {retry + 1}）：{e}", exc_info=True)
                    if retry == max_retries - 1:
                        return {"tool_call_id": tool_call_id, "tool_name": tool_name, "status": "error", "output": f"工具执行期间出错：{str(e)}"}
                    continue
        
        logger.error(f"经过 {max_retries} 次尝试后，在服务器 '{server_id}' 上执行 MCP 工具 '{tool_name}' 失败")
        return {"tool_call_id": tool_call_id, "tool_name": tool_name, "status": "error", "output": f"经过 {max_retries} 次尝试后执行工具 '{tool_name}' 失败"}

    async def _reconnect_server(self, server_id: str):
        """重新连接指定的 MCP 服务器"""
        try:
            # 清理旧连接
            if server_id in self.exit_stacks:
                try:
                    await self.exit_stacks[server_id].aclose()
                except Exception as e:
                    logger.warning(f"关闭 {server_id} 的旧 exit_stack 时出错：{e}")
                del self.exit_stacks[server_id]
            if server_id in self.sessions:
                del self.sessions[server_id]
            
            # 从 server_id 获取 URL
            server_index = int(server_id.split('_')[-1])
            if server_index >= len(self.server_urls):
                raise ValueError(f"{server_id} 的服务器索引无效")
            
            server_url = self.server_urls[server_index]
            
            # 重新建立连接
            logger.info(f"重新连接到 MCP 服务器 {server_id}，地址：{server_url}")
            self.exit_stacks[server_id] = AsyncExitStack()
            
            streams_context = sse_client(url=server_url)
            read_stream, write_stream = await self.exit_stacks[server_id].enter_async_context(streams_context)
            
            session_context = ClientSession(read_stream, write_stream)
            session = await self.exit_stacks[server_id].enter_async_context(session_context)
            
            await asyncio.wait_for(session.initialize(), timeout=15)
            self.sessions[server_id] = session
            
            # 重新注册工具
            response = await session.list_tools()
            for tool in response.tools:
                original_tool_name = tool.name 
                self.tool_registry[original_tool_name] = (
                    server_id, 
                    tool.description,
                    tool.inputSchema if hasattr(tool, 'inputSchema') else {} 
                )
            
            self._update_llm_tools()
            logger.info(f"成功重新连接到 MCP 服务器 {server_id}")
            
        except Exception as e:
            logger.error(f"重新连接到服务器 {server_id} 失败：{e}", exc_info=True)
            # 确保清理失败的重连尝试
            if server_id in self.exit_stacks:
                try:
                    await self.exit_stacks[server_id].aclose()
                except Exception:
                    pass
                del self.exit_stacks[server_id]
            if server_id in self.sessions:
                del self.sessions[server_id]
            raise

    async def _check_connection_health(self, server_id: str) -> bool:
        """检查连接健康状态"""
        try:
            session = self.sessions.get(server_id)
            if not session:
                return False
            
            await asyncio.wait_for(session.list_tools(), timeout=3)
            return True
        except Exception:
            return False

    def _chat_message_to_dict(self, chat_message: ChatMessage) -> Dict[str, Any]:
        """将 ChatMessage 对象转换为可序列化的字典"""
        return {
            "id": str(chat_message.id),
            "conversation_id": str(chat_message.conversation_id),
            "sequence_number": chat_message.sequence_number,
            "sender_type": chat_message.sender_type.value,
            "content": chat_message.content,
            "tool_call_id": chat_message.tool_call_id,
            "tool_name": chat_message.tool_name,
            "tool_arguments": chat_message.tool_arguments,
            "tool_call_thought": chat_message.tool_call_thought,
            "timestamp": chat_message.timestamp.isoformat() if chat_message.timestamp else None,
            "additional_kwargs": chat_message.additional_kwargs
        }

    async def stream_response(
        self,
        db: SQLAlchemySession,
        user_query: str,
        conversation_id: uuid.UUID      
    ) -> AsyncGenerator[Dict[str, Any], None]:
        
        if not self._initialized:
            await self.initialize()
        
        yield {"type": "info", "data": {"message": "MCPClientService 处理已启动"}}
        logger.info(f"处理对话 {conversation_id}：{user_query}")
        
        # 获取对话历史并转换为langchain消息格式
        conversation_history: List[ChatMessage] = chat_message_manager.get_history_by_conversation(db, conversation_id=conversation_id)
        langchain_messages: List[BaseMessage] = []
        
        try:
            for chat_message in conversation_history:
                sender_type = chat_message.sender_type
                content = chat_message.content
                tool_call_id = chat_message.tool_call_id
                additional_kwargs = chat_message.additional_kwargs or {}

                if sender_type == MessageSenderType.USER:
                    langchain_messages.append(HumanMessage(content=content))
                elif sender_type == MessageSenderType.SYSTEM:
                    langchain_messages.append(SystemMessage(content=content))
                elif sender_type == MessageSenderType.TOOL:
                    langchain_messages.append(ToolMessage(content=content, tool_call_id=tool_call_id))
                elif sender_type == MessageSenderType.AI:
                    tool_calls_data = additional_kwargs.get("tool_calls", [])
                    if tool_calls_data and isinstance(tool_calls_data, list) and len(tool_calls_data) > 0:
                        # 转换为 ToolCall 对象
                        tool_calls = []
                        for i, tc in enumerate(tool_calls_data):
                            if isinstance(tc, dict):
                                tool_calls.append(ToolCall(
                                    id=tc.get("id", f"call_{i}"),
                                    name=tc.get("name", "unknown"),
                                    args=tc.get("args", {})
                                ))
                        if tool_calls:
                            langchain_messages.append(AIMessage(content=content, tool_calls=tool_calls))
                        else:
                            langchain_messages.append(AIMessage(content=content))
                    else:
                        logger.info(f"对话 {conversation_id} 中的 AI 消息没有工具调用，内容：{content}")
                        langchain_messages.append(AIMessage(content=content))
        except Exception as e:
            logger.error(f"转换对话历史为 LangChain 消息时出错：{e}", exc_info=True)
            yield {"type": "error", "data": {"message": f"转换对话历史时出错: {str(e)}"}}
            yield {"type": "stream_end", "data": {"message": "由于转换错误，处理失败"}}
            return

        # 添加用户输入并存入数据库
        user_message_langchain = HumanMessage(content=user_query)
        
        created_user_chat_message: Optional[ChatMessage] = None
        try:
            created_user_chat_message = chat_message_manager.create(
                db=db,
                obj_in=ChatMessageCreate(
                    sender_type=MessageSenderType.USER,
                    content=user_query,
                    conversation_id=conversation_id
                )
            )
            langchain_messages.append(user_message_langchain)
            logger.debug(f"用户查询已保存，ID：{created_user_chat_message.id}，对话：{conversation_id}")
            yield {"type": "message_saved", "data": self._chat_message_to_dict(created_user_chat_message)}
        except Exception as e_user_msg:
            logger.error(f"保存用户查询到数据库失败，对话：{conversation_id}，错误：{e_user_msg}", exc_info=True)
            yield {"type": "error", "data": {"message": f"存储用户查询时出错: {str(e_user_msg)}"}}
            yield {"type": "stream_end", "data": {"message": "由于数据库错误，处理失败"}}
            return

        initial_ai_message_saved_to_db = False
        for iteration in count():
            yield {"type": "info", "data": {"message": f"LLM 迭代 {iteration + 1}"}}
            
            current_llm_response_text = ""
            llm_had_error = False
            pending_tool_calls = []
            
            try:
                llm_stream_generator = self.llm.invoke_with_tools(langchain_messages)
                async for llm_chunk in self._async_llm_generator(llm_stream_generator): 
                    chunk_type = llm_chunk.get("type")
                    chunk_data = llm_chunk.get("data")

                    if chunk_type == "content":
                        current_llm_response_text += chunk_data
                        yield llm_chunk
                    elif chunk_type == "reasoning":
                        yield llm_chunk
                    elif chunk_type == "complete_tool_calls":
                        # 处理完整的工具调用，若为自定义工具调用则无此类型
                        pending_tool_calls = chunk_data
                        yield {"type": "info", "data": {"message": f"收到 {len(pending_tool_calls)} 个工具调用"}}
                    elif chunk_type == "tool_call_progress":
                        # 工具调用构建进度，若为自定义工具调用则无此类型
                        pass
                    elif chunk_type == "total_tokens":
                        yield {"type": "info", "data": {"message": f"本次调用消耗 {chunk_data} tokens"}}
                    elif chunk_type == "error":
                        llm_had_error = True
                        logger.error(f"LLM 流报告错误：{chunk_data}")
                        yield llm_chunk
                        break

                    await asyncio.sleep(0)

                if llm_had_error:
                    logger.error("结束当前迭代")
                    if iteration == 0 and not initial_ai_message_saved_to_db and created_user_chat_message:
                        logger.warning(f"第一次迭代中 LLM 错误，在 AI 响应前。删除用户消息 {created_user_chat_message.id}")
                        try:
                            chat_message_manager.remove(db=db, id=created_user_chat_message.id)
                            logger.info(f"成功删除用户消息 {created_user_chat_message.id}")
                        except Exception as del_e:
                            logger.error(f"删除用户消息 {created_user_chat_message.id} 失败：{del_e}", exc_info=True)
                    break  
 
                # 删除 DeepSeek 模型输出的 <｜DSML｜function_calls> 块
                current_llm_response_text = re.sub(r"<｜DSML｜function_calls>.*?</｜DSML｜function_calls>", "", current_llm_response_text, flags=re.DOTALL).strip()

                if not settings.ENABLE_OPENAI_TOOLCALLS:
                    logger.debug(f"LLM 响应文本：{current_llm_response_text}")
                    pending_tool_calls = self._parse_llm_tool_calls(current_llm_response_text)

                if not pending_tool_calls:
                    # 如果没有工具调用，保存 AI 响应并结束迭代
                    ai_message_one_iter = AIMessage(content=current_llm_response_text)
                    langchain_messages.append(ai_message_one_iter)
                    created_ai_chat_message = chat_message_manager.create(
                        db=db,
                        obj_in=ChatMessageCreate(
                            sender_type=MessageSenderType.AI,
                            content=current_llm_response_text,
                            conversation_id=conversation_id
                        )
                    )
                    initial_ai_message_saved_to_db = True
                    logger.debug(f"没有工具调用，保存 AI 响应到数据库")
                    yield {"type": "message_saved", "data":self._chat_message_to_dict(created_ai_chat_message)}
                    break
                
                # 第一步：处理工具调用请求，构建工具调用对象并保存AIMessage到上下文和数据库
                tool_calls: List[ToolCall] = []
                parsed_tool_calls_for_execution = []  # 用于第二步执行的工具调用信息

                if not settings.ENABLE_OPENAI_TOOLCALLS:
                    for tool_call in pending_tool_calls:
                        tool_call_id = tool_call["id"]
                        tool_name = tool_call["tool_name"]
                        tool_arguments = tool_call["arguments"]
                        tool_call_thought = tool_call["thoughts"] 
                        
                        tool_calls.append( #langchain工具调用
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
                            "tool_call_thought": tool_call_thought
                        })
                    
                else:
                    for tool_call in pending_tool_calls:
                        tool_call_id = tool_call["id"]
                        tool_name = tool_call["function"]["name"]
                        try:
                            tool_arguments = json.loads(tool_call["function"]["arguments"])
                        except json.JSONDecodeError as e:
                            logger.error(f"解析工具参数失败：{tool_call['function']['arguments']}, 错误：{e}")
                            tool_arguments = {}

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
                            "tool_call_thought": "openAI toolcalling"
                        })

                ai_message_one_iter = AIMessage(
                    content=current_llm_response_text,
                    tool_calls=tool_calls
                )
                created_ai_chat_message = chat_message_manager.create(
                    db=db,
                    obj_in=ChatMessageCreate(
                        sender_type=MessageSenderType.AI,
                        content=current_llm_response_text,
                        additional_kwargs={"tool_calls": tool_calls},
                        conversation_id=conversation_id
                    )
                )

                
                yield {"type": "message_saved", "data":self._chat_message_to_dict(created_ai_chat_message)}
                
                # 将AI响应及工具调用请求加入langchain上下文
                langchain_messages.append(ai_message_one_iter)
                initial_ai_message_saved_to_db = True

                # 第二步：执行工具调用并储存结果
                tool_call_responses: List[ToolMessage] = []
                for tool_call_info in parsed_tool_calls_for_execution:
                    tool_call_id = tool_call_info["tool_call_id"]
                    tool_name = tool_call_info["tool_name"]
                    tool_arguments = tool_call_info["tool_arguments"]
                    tool_call_thought = tool_call_info["tool_call_thought"]
                    
                    if tool_name == "add_issue":
                        # 当为添加问题点时直接将工具调用结果存入数据库
                        if "title" in tool_arguments and "description" in tool_arguments:
                            title = tool_arguments["title"]
                            description = tool_arguments["description"]
                            try:
                                risk_item = risk_item_manager.create(
                                    db=db,
                                    obj_in=RiskItemCreate(
                                        title=title,
                                        description=description,
                                        review_session_id=conversation_manager.get(db, id=conversation_id).review_session_id,
                                        conversation_id=conversation_id,
                                    )
                                )
                                logger.info(f"问题点 '{title}' 添加成功，ID：{risk_item.id}")
                                tool_result_data = {
                                    "tool_call_id": tool_call_id, 
                                    "tool_name": tool_name, 
                                    "status": "success", 
                                    "output": f"问题点：{title} 已添加成功，ID：{risk_item.id}"
                                }
                            except Exception as e:
                                logger.error(f"添加问题点失败：{e}")
                                tool_result_data = {
                                    "tool_call_id": tool_call_id, 
                                    "tool_name": tool_name, 
                                    "status": "error", 
                                    "output": f"添加问题点失败：{str(e)}"
                                }
                        else:
                            tool_result_data = {
                                "tool_call_id": tool_call_id, 
                                "tool_name": tool_name, 
                                "status": "error", 
                                "output": "缺少必要参数：title 和 description"
                            }
                    else:
                        # 执行MCP工具调用
                        tool_result_data = await self._execute_mcp_tool_call(tool_call_id, tool_name, tool_arguments)

                    tool_output_content = str(tool_result_data.get("output", "工具无输出"))
                    
                    # 将工具调用结果加入历史并存入数据库
                    tool_call_responses.append(
                        ToolMessage(content=tool_output_content, tool_call_id=tool_call_id) 
                    )
                    created_tool_chat_message = chat_message_manager.create(
                        db=db,
                        obj_in=ChatMessageCreate(
                            sender_type=MessageSenderType.TOOL,
                            content=tool_output_content,
                            conversation_id=conversation_id,
                            tool_call_id=tool_call_id,
                            tool_name=tool_name,
                            tool_arguments=json.dumps(tool_arguments, ensure_ascii=False),
                            tool_call_thought=tool_call_thought
                        )
                    )
                    yield {"type": "message_saved", "data":self._chat_message_to_dict(created_tool_chat_message)}
                
                # 当本次调用工具全是添加问题点时不自动继续
                if all(tool_info["tool_name"] == "add_issue" for tool_info in parsed_tool_calls_for_execution):
                    break 
                
                # 将所有工具调用结果添加到消息历史中
                langchain_messages.extend(tool_call_responses)

            except Exception as e:
                logger.error(f"MCPClientService 迭代 {iteration + 1} 期间出错：{e}", exc_info=True)
                if iteration == 0 and not initial_ai_message_saved_to_db and created_user_chat_message:
                    logger.warning(f"第一次迭代错误（{e}），在 AI 响应前。删除用户消息 {created_user_chat_message.id}")
                    try:
                        chat_message_manager.remove(db=db, id=created_user_chat_message.id)
                        logger.info(f"成功删除用户消息 {created_user_chat_message.id}")
                    except Exception as del_e:
                        logger.error(f"删除用户消息 {created_user_chat_message.id} 失败：{del_e}", exc_info=True)
                
                yield {"type": "error", "data": {"message": f"服务错误: {str(e)}"}}
                break 

        # if iteration + 1 >= self.max_tool_iterations and self.max_tool_iterations > 0 : 
        #     yield {"type": "info", "data": {"message": "已达到最大工具迭代次数"}}

        yield {"type": "stream_end", "data": {"message": "处理完成"}}

    async def _async_llm_generator(self, sync_generator) -> AsyncGenerator[Dict[str, Any], None]:
        """将同步生成器转换为异步生成器"""
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            loop = asyncio.get_event_loop()
            
            try:
                while True:
                    try:
                        chunk = await loop.run_in_executor(executor, next, sync_generator, None)
                        if chunk is None:
                            break
                        yield chunk
                        await asyncio.sleep(0)
                    except StopIteration:
                        break
            except Exception as e:
                logger.error(f"异步 LLM 生成器错误：{e}")
                yield {"type": "error", "data": f"LLM 生成器错误：{str(e)}"}

if __name__ == "__main__":
    from time import sleep
    import asyncio
    import uuid
    from app.db.db_session import SessionLocal
    from app.db.crud.crud_conversation import conversation_manager
    from app.schemas.sch_conversation import ConversationCreate
    from app.db.models.conversation import MessageSenderType 
    from app.core.config import settings 

    async def run_mcp_client_service_test():
        try:
            mcp_client = MCPClientService()
            print("MCPClientService 已初始化")
        except ValueError as e:
            print(f"初始化 LLM 或 MCPClientService 时出错：{e}")
            return
        except Exception as e:
            print(f"MCPClientService 初始化期间意外错误：{e}")
            return

        try:
            print("正在初始化 MCP 客户端（连接到服务器）...")
            await mcp_client.initialize()
            if not mcp_client._initialized:
                print("MCP 客户端初始化失败。请检查 MCP 服务器状态和 URL")
                await mcp_client.acleanup()
                return
            
            if not mcp_client.tool_registry:
                logger.error("MCPClientService 未注册任何工具。请检查 MCP 服务器配置和工具注册")
            
            tools_description_for_prompt = mcp_client.get_mcp_tools_description()
            print(f"\n提示的工具描述：\n{tools_description_for_prompt}\n")

            db = SessionLocal()
            print("数据库会话已创建")

            try:
                review_session = review_session_manager.get(db, id=105) 
                new_conversation = conversation_manager.create(
                    db, obj_in=ConversationCreate(review_session_id=review_session.id), 
                    tools_desc=tools_description_for_prompt
                )
                new_conversation_id = new_conversation.id
                print(f"创建新对话，ID：{new_conversation_id}")
            except Exception as e:
                print(f"创建对话时出错：{e}")
                exit(1)

            while True:
                user_query = input("\n请输入查询内容（'new'来创建新对话或输入 'exit' 退出）：")
                if user_query.lower() == "exit":
                    break
                elif user_query.lower() == "new":
                    new_conversation = conversation_manager.create(
                        db, obj_in=ConversationCreate(review_session_id=review_session.id), 
                        tools_desc=tools_description_for_prompt
                    )
                    new_conversation_id = new_conversation.id
                    print(f"创建新对话，ID：{new_conversation_id}")
                    continue
                try:
                    is_reasoning = False
                    async for event in mcp_client.stream_response(db, user_query, new_conversation_id):
                        if event["type"] == "reasoning":
                            if is_reasoning == False:
                                print(f"<think>")
                                is_reasoning = True
                            print(f"{event['data']}", end="", flush=True)                      
                        elif event["type"] == "content":
                            if is_reasoning == True:
                                print(f"</think>")
                                is_reasoning = False
                            print(f"{event['data']}", end="", flush=True)
                        elif event["type"] == "tool_call_request_parsed":
                            print(f"工具调用参数: {event['data']}")
                        elif event["type"] == "tool_result":
                            print(f"工具调用结果: {event['data']}")
                except Exception as e:
                    print(f"查询 '{user_query}' 的 stream_response 期间出错：{e}")
                sleep(2) 

        except ConnectionRefusedError:
            print("错误：连接被拒绝。请确保 MCP 服务器正在运行且可访问")
        except Exception as e:
            print(f"测试期间发生意外错误：{e}")
        finally:
            if hasattr(mcp_client, '_initialized') and mcp_client._initialized:
                print("正在清理 MCPClientService 资源...")
                await mcp_client.acleanup()
                print("清理完毕")
            if db:
                db.close()
                print("数据库已关闭")

    asyncio.run(run_mcp_client_service_test())