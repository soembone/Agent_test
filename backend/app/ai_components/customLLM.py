import json
import aiohttp
from annotated_types import T
import requests
from typing import Any, Generator, Dict, List, Optional, Union
from langchain_core.language_models.llms import LLM
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
import urllib3

import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir)) 
sys.path.insert(0, project_root)
from app.core.config import settings, get_logger

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = get_logger(__name__)

class SiliconFlowLLM(LLM):
    api_key: str = settings.SILICONFLOW_API_KEY
    model_name: str = settings.LLM_MODEL_NAME 
    streaming: bool = True
    enable_thinking: bool = False 

    enable_openai_tools: bool = settings.ENABLE_OPENAI_TOOLCALLS  # 是否启用OpenAI工具调用
    available_tools: List[Dict[str, Any]] = []  # OpenAI工具列表
    
    @property
    def _llm_type(self) -> str:
        return "SiliconFlowLLM" 
        
    def __init__(
        self, 
        model_name: str, 
        streaming: bool, 
        enable_thinking: bool = False,
        tools: Optional[List[Dict[str, Any]]] = None
    ):
        super().__init__()
        self.model_name = model_name
        self.streaming = streaming
        self.enable_thinking = enable_thinking
        self.available_tools = tools or []
        if not self.api_key:
            logger.error("未设置SiliconFlow API密钥。")
            raise ValueError("SiliconFlow API key is not set.")

    def _convert_mcp_tools_to_openai_format(self, mcp_tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """将MCP工具格式转换为OpenAI格式"""
        openai_tools = []
        for tool in mcp_tools:
            openai_tool = {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["inputSchema"]
                }
            }
            openai_tools.append(openai_tool)
        return openai_tools

    def _call(self, prompt: str, stop: list[str] | None = None, run_manager = None, **kwargs: Any) -> str:
        api_messages = [{"role": "user", "content": prompt}]
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": 'Bearer ' + self.api_key
        }
        
        # 准备工具
        tools = []
        if self.available_tools:
            tools = self._convert_mcp_tools_to_openai_format(self.available_tools)
        
        payload = {
            "messages": api_messages,
            "stream": False,
            "model": self.model_name,
            "temperature": 0, 
            "top_p": 1.0,
            "response_format": {"type": "text"},
            "enable_thinking": True,
            "max_tokens": 163840
        }

        # 如果启用OpenAI工具调用且有可用工具，则添加到payload
        if self.enable_openai_tools and self.available_tools:
            tools = self._convert_mcp_tools_to_openai_format(self.available_tools)
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
            
        data = json.dumps(payload, ensure_ascii=False)
        try:
            response = requests.post(
                url="https://api.siliconflow.cn/v1/chat/completions", 
                headers=headers,
                data=data,
                stream=False,
            )
            response.raise_for_status()
            response_json = response.json()
            if 'choices' in response_json and len(response_json['choices']) > 0:
                message = response_json['choices'][0].get('message', {})
                
                # 检查是否有工具调用
                tool_calls = message.get('tool_calls')
                if tool_calls:
                    # 返回工具调用信息
                    return json.dumps({
                        "type": "tool_calls",
                        "tool_calls": tool_calls,
                        "content": message.get('content', "")
                    })
                
                return message.get('content', "")
            return ""
        except Exception as e:
            logger.error(f"SiliconFlowLLM _call错误: {str(e)}")
            return f"Error in SiliconFlowLLM _call: {str(e)}"

    async def ainvoke(self, messages: List[BaseMessage]) -> str:
        """异步调用LLM"""
        api_messages = []
        for msg in messages:
            if msg.type == "ai":
                role = "assistant"
            elif msg.type == "system":
                role = "system"
            else:
                role = "user"
            api_messages.append({"role": role, "content": msg.content})

        logger.debug(f"准备发送API消息: {api_messages}")

        headers = {
            "Content-Type": "application/json",
            "Authorization": 'Bearer ' + self.api_key
        }
        
        payload = {
            "messages": api_messages,
            "stream": False,
            "model": self.model_name,
            "temperature": 0, 
            "top_p": 1.0,
            "response_format": {"type": "text"},
        }

        # 如果启用OpenAI工具调用且有可用工具，则添加到payload
        if self.enable_openai_tools and self.available_tools:
            tools = self._convert_mcp_tools_to_openai_format(self.available_tools)
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
            
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url="https://api.siliconflow.cn/v1/chat/completions",
                    headers=headers,
                    json=payload
                ) as response:
                    response.raise_for_status()
                    response_json = await response.json()
                    
                    if 'choices' in response_json and len(response_json['choices']) > 0:
                        message = response_json['choices'][0].get('message', {})
                        
                        # 检查是否有工具调用
                        tool_calls = message.get('tool_calls')
                        if tool_calls:
                            # 返回工具调用信息
                            return json.dumps({
                                "type": "tool_calls",
                                "tool_calls": tool_calls,
                                "content": message.get('content', "")
                            }, ensure_ascii=False)
                        
                        return message.get('content', "")
                    return ""
                    
        except Exception as e:
            logger.error(f"SiliconFlowLLM异步调用错误: {str(e)}")
            return f"Error in SiliconFlowLLM async call: {str(e)}"


    def invoke_with_tools(self, messages: List[BaseMessage]) -> Generator[Dict[str, Any], None, None]:
        """支持工具调用的流式方法"""
        api_messages = []
        for msg in messages:
            if msg.type == "ai":
                role = "assistant"
                message_dict = {"role": role, "content": msg.content}
                
                # 处理AI消息可能包含的工具调用
                if hasattr(msg, 'tool_calls') and msg.tool_calls:
                    # 转换工具调用格式为OpenAI格式
                    openai_tool_calls = []
                    for tool_call in msg.tool_calls:
                        openai_tool_call = {
                            "id": tool_call.get('id', ''),
                            "type": "function",
                            "function": {
                                "name": tool_call.get('name', ''),
                                "arguments": json.dumps(tool_call.get('args', {}), ensure_ascii=False)
                            }
                        }
                        openai_tool_calls.append(openai_tool_call)
                    message_dict["tool_calls"] = openai_tool_calls
                
                api_messages.append(message_dict)
            elif msg.type == "system":
                role = "system"
                api_messages.append({"role": role, "content": msg.content})
            elif msg.type == "tool":
                # 处理工具消息
                api_messages.append({
                    "role": "tool",
                    "content": msg.content,
                    "tool_call_id": getattr(msg, 'tool_call_id', '')
                })
            else:
                role = "user"
                api_messages.append({"role": role, "content": msg.content})

        logger.debug(f"SiliconFlowLLM invoke_with_tools 消息: {api_messages}")

        headers = {
            "Content-Type": "application/json",
            "Authorization": 'Bearer ' + self.api_key
        }
        
        payload = {
            "messages": api_messages,
            "stream": True, 
            "model": self.model_name,
            "temperature": 0,
            "top_p": 0.1,
            "response_format": {"type": "text"},
            "enable_thinking": False
        }
        
        # 只有在启用OpenAI工具调用且有可用工具时才添加tools
        if self.enable_openai_tools and self.available_tools:
            tools = self._convert_mcp_tools_to_openai_format(self.available_tools)
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
            
        data = json.dumps(payload, ensure_ascii=False)
        
        try:
            response = requests.post(
                url="https://api.siliconflow.cn/v1/chat/completions",
                headers=headers,
                data=data,
                stream=True,
            )
            response.raise_for_status()
            yield from self._process_stream_with_tools(response)

        except requests.exceptions.RequestException as e:
            logger.error(f"SiliconFlowLLM流式请求响应错误: {str(e)}")
            try:
                error_detail = response.text if 'response' in locals() else "No response text"
                logger.error(f"错误详情: {error_detail}")
                yield {"type": "error", "data": f"SiliconFlowLLM Request Error: {str(e)}, Detail: {error_detail}"}
            except:
                yield {"type": "error", "data": f"SiliconFlowLLM Request Error: {str(e)}"}
        except Exception as e:
            logger.error(f"SiliconFlowLLM流错误: {str(e)}")
            yield {"type": "error", "data": f"SiliconFlowLLM Error: {str(e)}"}

    def _process_stream_with_tools(self, response: requests.Response) -> Generator[Dict[str, Any], None, None]:
        """处理可能包含工具调用的流式响应"""
        # 聚合工具调用信息
        tool_calls_buffer = {}
        
        try:
            for line_bytes in response.iter_lines():
                if not line_bytes: 
                    continue
                line_decoded = ""
                try:
                    line_decoded = line_bytes.decode('utf-8').strip()
                    
                    if line_decoded.startswith("data: "):
                        line_decoded = line_decoded[len("data: "):].strip()
                    if line_decoded == '[DONE]':
                        # 在结束时输出完整的工具调用
                        if tool_calls_buffer:
                            complete_tool_calls = []
                            for index, tool_call in tool_calls_buffer.items():
                                complete_tool_calls.append({
                                    "index": tool_call["index"],
                                    "id": tool_call["id"],
                                    "type": tool_call["type"],
                                    "function": {
                                        "name": tool_call["function"]["name"],
                                        "arguments": tool_call["function"]["arguments"]
                                    }
                                })
                            yield {"type": "complete_tool_calls", "data": complete_tool_calls}
                        break 
                    if not line_decoded: 
                        continue
                        
                    chunk = json.loads(line_decoded)
                    choices = chunk.get("choices")
                    if choices and len(choices) > 0:
                        choice = choices[0] 
                        if choice.get("finish_reason") is not None:
                            total_tokens = chunk.get("usage", {}).get("total_tokens")
                            if total_tokens:
                                yield {"type": "total_tokens", "data": total_tokens}

                        delta = choice.get("delta", {}) 
                        if delta: 
                            reasoning_content = delta.get("reasoning_content")
                            content = delta.get("content")
                            tool_calls = delta.get("tool_calls")

                            if reasoning_content is not None: 
                                yield {"type": "reasoning", "data": reasoning_content}
                            if content is not None: 
                                yield {"type": "content", "data": content}
                            if tool_calls is not None:
                                # 处理工具调用流式数据
                                for tool_call in tool_calls:
                                    index = tool_call.get("index", 0)
                                    # 初始化或更新工具调用缓冲区
                                    if index not in tool_calls_buffer:
                                        tool_calls_buffer[index] = {
                                            "index": index,
                                            "id": tool_call.get("id"),
                                            "type": tool_call.get("type"),
                                            "function": {
                                                "name": "",
                                                "arguments": ""
                                            }
                                        }
                                    
                                    # 更新工具调用信息
                                    if tool_call.get("id"):
                                        tool_calls_buffer[index]["id"] = tool_call["id"]
                                    if tool_call.get("type"):
                                        tool_calls_buffer[index]["type"] = tool_call["type"]
                                    
                                    function_data = tool_call.get("function", {})
                                    if function_data.get("name"):
                                        tool_calls_buffer[index]["function"]["name"] = function_data["name"]
                                    if function_data.get("arguments") is not None:
                                        tool_calls_buffer[index]["function"]["arguments"] += function_data["arguments"]
                                    
                                    # 输出工具调用进度
                                    yield {"type": "tool_call_progress", "data": {
                                        "index": index,
                                        "function_name": tool_calls_buffer[index]["function"]["name"],
                                        "arguments_progress": tool_calls_buffer[index]["function"]["arguments"]
                                    }}
                            
                except json.JSONDecodeError:
                    logger.warning(f"SiliconFlowLLM 处理时发生 JSONDecodeError: '{line_decoded}'")
                    yield {"type": "error", "data": f"SiliconFlowLLM JSONDecodeError: '{line_decoded}'"}
                except Exception as e:
                    logger.warning(f"SiliconFlowLLM 处理行数据 '{line_decoded}' 时出错: {str(e)}")
                    yield {"type": "error", "data": f"SiliconFlowLLM Error processing line: {str(e)}"}
            
        except requests.exceptions.ChunkedEncodingError as e:
            logger.error(f"SiliconFlowLLM 分块编码错误: {str(e)}")
            yield {"type": "error", "data": f"SiliconFlowLLM ChunkedEncodingError: {str(e)}"}
        except Exception as e:
            logger.error(f"SiliconFlowLLM 流错误: {str(e)}")
            yield {"type": "error", "data": f"SiliconFlowLLM Stream Error: {str(e)}"}

    @property
    def _identifying_params(self) -> Dict[str, Any]: 
        return {
            "model_name": self.model_name, 
            "streaming": self.streaming,
            "tools_count": len(self.available_tools)
        }

class KunLunLLM(LLM):
    # AppCode for the specific URL below
    appcode: str = 'eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJhMDJmZmI2MTU2OTQ0NTFjOWI3ZDdlMDM2MjM3NzhhZCIsImlzcyI6ImFwaS1hdXRoLWtleSIsImV4cCI6NDkxMTM1NDkxNX0.KqdmOEkWjpuCiPIyfLjUl63iWgSrnNpWs8Mc4WGayCjNKIrrIfgFl_zLiXivGpsTCWYLoaXfBNu1sYAoRzeeku7_Oc6gFT16E76kKmtqJmATuhjG8mJcgGskOTeui1pYTNsZQ5dLGiaZfCedQ-xtE0iVJrnF9ZFpNWDoRUKnvxEyTKh7d6J3RE1dyJsNw_XF308_ExmrHfwRLC6DoJFEej3Z_1lMBeA9ZDiDqs29eFGSMlRdxqxBexeJFxiQRFnugQBg0oqkaH9dOAtREBA4QCO9K-TYAtjcPWhHSPVIZsy4i0Bpz_xcPI6Y3Ax5xTjwnpUut-As5m-P5_9207VA1Q'
    model_name: str = "DeepSeekR1DistillQwen32B"
    streaming: bool = True
    available_tools: List[Dict[str, Any]] = []  # Added for compatibility but unused
    
    @property
    def _llm_type(self) -> str:
        return "KunLun"
    
    def __init__(
        self, 
        model_name: str = "DeepSeekR1DistillQwen32B", 
        streaming: bool = False, 
        enable_thinking: bool = False,
        tools: Optional[List[Dict[str, Any]]] = None
    ):
        super().__init__()
        self.streaming = streaming
        if model_name:
            self.model_name = model_name
        self.available_tools = tools or []

    def _call(self, prompt: str, stop: list[str] | None = None, run_manager = None, **kwargs: Any) -> str:
        api_messages = [{"role": "user", "content": prompt}]
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": 'Bearer ' + self.appcode
        }

        payload = {
            "messages": api_messages,
            "stream": False,
            "model": self.model_name
        }

        data = json.dumps(payload)
        
        try:
            response = requests.post(
                url="https://platform.ai.cnpc/kunlun/ingress/api/h3t-hhrrkk/4357c26f9edc46649d4551a340797aff/ai-49aef801a692416983bd31b8fc1deced/service-131ed45355ac4dc29f935d8f1e9f405e/v1/chat/completions",
                headers=headers,
                data=data,
                verify=False,
                stream=False,
            )
            
            response_json = response.json()
            if 'choices' in response_json and len(response_json['choices']) > 0:
                return response_json['choices'][0]['message']['content']
            return ""
        except Exception as e:
            logger.error(f"KunLunLLM _call Error: {str(e)}")
            return f"Error: {str(e)}"
    
    def invoke_with_tools(self, messages: List[BaseMessage]) -> Generator[Dict[str, Any], None, None]:
        """Supports streaming but ignores tools for KunLunLLM to maintain interface compatibility"""
        api_messages = []
        for msg in messages:
            role = "user" if msg.type == "human" else "assistant" if msg.type == "ai" else "system"
            api_messages.append({"role": role, "content": msg.content})
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": 'Bearer ' + self.appcode
        }

        payload = {
            "messages": api_messages,
            "stream": True,
            "model": self.model_name
        }

        data = json.dumps(payload)
        
        try:
            response = requests.post(
                url="https://platform.ai.cnpc/kunlun/ingress/api/h3t-hhrrkk/4357c26f9edc46649d4551a340797aff/ai-49aef801a692416983bd31b8fc1deced/service-131ed45355ac4dc29f935d8f1e9f405e/v1/chat/completions",
                headers=headers,
                data=data,
                verify=False,
                stream=True,
            )
            
            yield from self._process_stream(response)
            
        except Exception as e:
            yield {"type": "error", "data": f"KunLunLLM Error: {str(e)}"}

    def _process_stream(self, response) -> Generator[Dict[str, Any], None, None]:
        """Process stream from KunLunLLM"""
        last_content = None
        for line in response.iter_lines():
            if line:
                line = line.decode('utf-8')
                if line.startswith('data: '):
                    line = line[6:]  # Skip 'data: ' prefix
                if line.strip() == '[DONE]':
                    break
                try:
                    chunk = json.loads(line)
                    if "choices" in chunk and len(chunk["choices"]) > 0:
                        if "delta" in chunk["choices"][0] and "content" in chunk["choices"][0]["delta"]:
                            content = chunk["choices"][0]["delta"]["content"]
                            # Current content minus previous content, kunlun model bug fix
                            if last_content is not None:
                                output = content.replace(last_content, "", 1) 
                                last_content = content
                            else:
                                output = content
                                last_content = content
                                
                            yield {"type": "content", "data": output}
                except json.JSONDecodeError:
                     logger.warning(f"KunLunLLM JSONDecodeError: {line}")

    @property
    def _identifying_params(self) -> Dict[str, Any]:
        return {"model_name": self.model_name}

def get_llm_instance(
    model_name=settings.LLM_MODEL_NAME, 
    streaming=True, enable_thinking=False, 
    tools=None
) -> Union[SiliconFlowLLM, KunLunLLM]:
    
    # 根据模型名称判断使用哪个LLM实例
    if model_name and "kunlun" in model_name.lower():
         actual_model_name = "DeepSeekR1DistillQwen32B"
         llm = KunLunLLM(
            model_name=actual_model_name,
            streaming=streaming,
            tools=tools
        )
         return llm

    llm = SiliconFlowLLM(
        model_name=model_name, 
        streaming=streaming,
        enable_thinking=enable_thinking, 
        tools=tools
    )
    return llm

def create_mcp_tools_from_response(mcp_tools_response) -> List[Dict[str, Any]]:
    """从MCP服务器响应创建工具列表"""
    tools = []
    for tool in mcp_tools_response.tools:
        tool_dict = {
            "name": tool.name,
            "description": tool.description,
            "inputSchema": tool.inputSchema
        }
        tools.append(tool_dict)
    return tools

if __name__ == "__main__":
    from langchain_core.messages import SystemMessage, HumanMessage

    def test_siliconflow_llm_with_tools():
        """
        测试 SiliconFlowLLM 的工具调用功能。
        """
        print("Initializing SiliconFlowLLM with tools...")
        
        # 模拟MCP工具
        mock_tools = [
            {
                "name": "query_database",
                "description": "在 PostgreSQL 数据库中执行 SQL 查询并返回结果，只允许 SELECT 语句。",
                "inputSchema": {
                    "properties": {
                        "query": {"title": "Query", "type": "string"}
                    },
                    "required": ["query"],
                    "title": "query_databaseArguments",
                    "type": "object"
                }
            },
            {
                "name": "add_risk",
                "description": "添加风险项到风险清单。",
                "inputSchema": {
                    "properties": {
                        "title": {"title": "Title", "type": "string"},
                        "description": {"title": "Description", "type": "string"}
                    },
                    "required": ["title", "description"],
                    "title": "add_riskArguments",
                    "type": "object"
                }
            }
        ]
        
        try:
            llm = get_llm_instance(tools=mock_tools) 
            print(f"Using model: {llm.model_name}")
            print(f"Available tools: {len(llm.available_tools)}")
            for tool in llm.available_tools:
                print(f"  - {tool['name']}: {tool['description']}")
                
            if not llm.api_key:
                print("Error: SiliconFlow API key is not configured.")
                return
        except Exception as e:
            print(f"Error during LLM initialization: {e}")
            return

        # 测试工具调用
        print("\n--- Testing Tool Call ---")
        messages_with_tools = [
            SystemMessage(content="你是一个AI助手，可以使用工具来帮助用户。"),
            HumanMessage(content="请查询数据库中所有用户的信息")
        ]
        
        print("Request Messages:")
        for msg in messages_with_tools:
            print(f"- {msg.type.capitalize()}: {msg.content}")
        
        print("\nResponse with Tool Calls:")
        try:
            current_arguments = {}  # 用于跟踪当前参数构建进度
            
            for chunk in llm.invoke_with_tools(messages_with_tools):
                chunk_type = chunk.get("type")
                chunk_data = chunk.get("data")
                
                if chunk_type == "content":
                    print(chunk_data, end="", flush=True)
                elif chunk_type == "tool_call_progress":
                    # 显示工具调用构建进度
                    index = chunk_data["index"]
                    function_name = chunk_data["function_name"]
                    arguments_progress = chunk_data["arguments_progress"]
                    # 只在参数发生变化时输出
                    if index not in current_arguments or current_arguments[index] != arguments_progress:
                        current_arguments[index] = arguments_progress
                        if function_name:
                            print(f"\n[Tool Call Progress] {function_name}: {arguments_progress}", end="", flush=True)
                elif chunk_type == "complete_tool_calls":
                    # 输出完整的工具调用
                    print(f"\n\n[Complete Tool Calls]:")
                    for tool_call in chunk_data:
                        print(f"  Tool: {tool_call['function']['name']}")
                        print(f"  ID: {tool_call['id']}")
                        try:
                            # 尝试解析参数为JSON格式显示
                            args = json.loads(tool_call['function']['arguments'])
                            print(f"  Arguments: {json.dumps(args, indent=4, ensure_ascii=False)}")
                        except json.JSONDecodeError:
                            print(f"  Arguments: {tool_call['function']['arguments']}")
                        print()
                elif chunk_type == "tool_calls":
                    # 调试原始工具调用输出
                    pass  
                elif chunk_type == "reasoning":
                    print(f"\n[Reasoning]: {chunk_data}")
                elif chunk_type == "total_tokens":
                    print(f"\n[Tokens Used]: {chunk_data}")
                elif chunk_type == "error":
                    print(f"\n[Error]: {chunk_data}")
                    break
                    
            print("\n--- Tool Call Test Completed ---")
        except Exception as e:
            print(f"\nError during tool call test: {e}")

    def test_kunlun_llm():
        """
        测试 KunLunLLM (DeepSeekR1DistillQwen32B) 的基本功能。
        """
        print("\n\n===== 测试 KunLunLLM (DeepSeekR1DistillQwen32B) =====")
        
        try:
            # 使用通用名称 "kunlun" 初始化，测试映射逻辑
            llm = get_llm_instance(model_name="kunlun")
            print(f"Using model: {llm.model_name}")
            print(f"Class: {type(llm).__name__}")
            
            if not llm.appcode:
                print("Error: KunLun APPCODE is not configured.")
        except Exception as e:
            print(f"Error during LLM initialization: {e}")
            return

        messages = [
            SystemMessage(content="你是一个有用的AI助手。"),
            HumanMessage(content="你好，请介绍一下你自己。")
        ]
        
        print("\nRequest Messages:")
        for msg in messages:
            print(f"- {msg.type.capitalize()}: {msg.content}")
            
        print("\nStreamed Response:")
        try:
            full_content = ""
            for chunk in llm.invoke_with_tools(messages):
                chunk_type = chunk.get("type")
                chunk_data = chunk.get("data")
                
                if chunk_type == "content":
                    print(chunk_data, end="", flush=True)
                    full_content += chunk_data
                elif chunk_type == "error":
                    print(f"\n[Error]: {chunk_data}")
            
            print(f"\n\nFull response length: {len(full_content)}")
            print("\n--- KunLun Test Completed ---")
            
        except Exception as e:
            print(f"\nError during KunLun test: {e}")

    # 运行测试
    # test_siliconflow_llm_with_tools()
    test_kunlun_llm()