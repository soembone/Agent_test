"""
MCP工具管理器 - 封装MCP连接和工具调用逻辑，提供可复用的MCP功能
"""
import json
import asyncio
import aiohttp
from typing import List, Dict, Any, Optional, Tuple
from contextlib import AsyncExitStack
from mcp import ClientSession
from mcp.client.sse import sse_client

import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir)) 
sys.path.insert(0, project_root)

from app.core.config import settings, get_logger

logger = get_logger(__name__)


class MCPToolManager:
    """MCP工具管理器 - 提供MCP连接和工具调用的核心功能"""
    
    def __init__(self):
        self.server_urls = settings.MCP_SERVER_URLS.split(',') if settings.MCP_SERVER_URLS else []
        self.sessions: Dict[str, ClientSession] = {}
        self.tool_registry: Dict[str, Tuple[str, str, Dict]] = {}
        self.exit_stacks: Dict[str, AsyncExitStack] = {}
        self._initialized = False
    
    async def initialize(self):
        """初始化MCP连接"""
        if self._initialized:
            return

        for i, server_url in enumerate(self.server_urls):
            server_id = f"mcp_server_{i}"
            logger.info(f"尝试连接到 MCP 服务器 {server_id}，地址：{server_url}")
            
            try:
                self.exit_stacks[server_id] = AsyncExitStack()
                
                # 建立连接
                streams_context = sse_client(url=server_url)
                read_stream, write_stream = await self.exit_stacks[server_id].enter_async_context(streams_context)
                
                session_context = ClientSession(read_stream, write_stream)
                session = await self.exit_stacks[server_id].enter_async_context(session_context)
                
                # 初始化会话
                await asyncio.wait_for(session.initialize(), timeout=15)
                self.sessions[server_id] = session
                
                # 注册工具
                response = await session.list_tools()
                for tool in response.tools:
                    self.tool_registry[tool.name] = (server_id, tool.description, tool.inputSchema)
                
                logger.info(f"成功连接到 MCP 服务器 {server_id}，注册工具数量：{len(response.tools)}")
                
            except asyncio.TimeoutError:
                logger.warning(f"连接到 MCP 服务器 {server_id} 超时")
                if server_id in self.exit_stacks:
                    try:
                        await self.exit_stacks[server_id].aclose()
                    except:
                        pass
                    del self.exit_stacks[server_id]
                    
            except ConnectionRefusedError:
                logger.warning(f"无法连接到 MCP 服务器 {server_id}，连接被拒绝")
                if server_id in self.exit_stacks:
                    try:
                        await self.exit_stacks[server_id].aclose()
                    except:
                        pass
                    del self.exit_stacks[server_id]
                    
            except Exception as e:
                logger.error(f"连接到 MCP 服务器 {server_id} 失败：{e}")
                if server_id in self.exit_stacks:
                    try:
                        await self.exit_stacks[server_id].aclose()
                    except:
                        pass
                    del self.exit_stacks[server_id]

        if not self.tool_registry and self.server_urls:
            logger.warning("未从任何 MCP 服务器注册工具")
        elif not self.server_urls:
            logger.info("未配置 MCP 服务器 URL")
            
        self._initialized = True

    def _process_mcp_response(self, content: str, tool_name: str) -> str:
        """处理MCP服务器返回的响应，格式化为标准Markdown表格"""
        try:
            # 尝试解析JSON字符串
            parsed_data = json.loads(content)
            
            # 对于数据库查询工具，将解析后的数据重新格式化为标准Markdown表格
            if tool_name == "query_database":
                if isinstance(parsed_data, list):
                    # 如果是列表，格式化为标准Markdown表格
                    if not parsed_data:
                        return "查询结果为空"
                    
                    return self._format_to_markdown_table(parsed_data)
                
                elif isinstance(parsed_data, dict):
                    # 如果是错误响应字典
                    if "error" in parsed_data:
                        return f"错误: {parsed_data['error']}"
                    elif "message" in parsed_data:
                        return parsed_data["message"]
                    else:
                        # 其他字典类型，格式化输出
                        return json.dumps(parsed_data, ensure_ascii=False, indent=2)
                
                else:
                    return str(parsed_data)
            
            else:
                # 对于其他工具，如果是字典/列表，格式化输出；否则返回原始字符串
                if isinstance(parsed_data, (dict, list)):
                    return json.dumps(parsed_data, ensure_ascii=False, indent=2)
                else:
                    return str(parsed_data)
        
        except json.JSONDecodeError:
            # 如果不是JSON格式，尝试检测是否是文本表格格式
            logger.debug(f"工具 '{tool_name}' 返回的内容不是JSON格式，检查是否为文本表格")
            return self._parse_text_table_to_markdown(content)
        except Exception as e:
            logger.warning(f"处理MCP响应时出错：{e}，返回原始内容")
            return content
    
    def _format_to_markdown_table(self, data_list: list) -> str:
        """将数据列表格式化为标准Markdown表格"""
        if not data_list:
            return "无数据"
        
        if not isinstance(data_list[0], dict):
            # 如果不是字典列表，直接转换为字符串
            return str(data_list)
        
        # 获取所有可能的列名
        all_headers = set()
        for row in data_list:
            if isinstance(row, dict):
                all_headers.update(row.keys())
        
        headers = list(all_headers)
        
        # 构建Markdown表格
        result_lines = []
        
        # 表头
        header_line = "| " + " | ".join(headers) + " |"
        result_lines.append(header_line)
        
        # 分隔线
        separator_line = "| " + " | ".join(["---"] * len(headers)) + " |"
        result_lines.append(separator_line)
        
        # 数据行
        for row in data_list:
            if isinstance(row, dict):
                row_values = []
                for header in headers:
                    value = row.get(header, "")
                    # 处理None值和长文本
                    if value is None:
                        value = ""
                    else:
                        value = str(value)
                        # 清理可能影响表格格式的字符
                        value = value.replace("|", "\\|").replace("\n", " ").replace("\r", "")
                    row_values.append(value)
                
                row_line = "| " + " | ".join(row_values) + " |"
                result_lines.append(row_line)
        
        return "\n".join(result_lines)
    
    def _parse_text_table_to_markdown(self, content: str) -> str:
        """解析文本表格格式并转换为标准Markdown表格"""
        try:
            lines = content.strip().split('\n')
            if len(lines) < 2:
                return content
            
            # 检查是否包含分隔符行（如 ---- ）
            separator_line_index = -1
            for i, line in enumerate(lines):
                if '-' in line and len(line.strip()) > 10:  # 可能的分隔符行
                    separator_line_index = i
                    break
            
            if separator_line_index == -1:
                # 没有找到分隔符行，不是表格格式
                return content
            
            # 解析表头
            header_line = lines[separator_line_index - 1] if separator_line_index > 0 else ""
            headers = [h.strip() for h in header_line.split('|') if h.strip()]
            
            if not headers:
                return content
            
            # 构建Markdown表格
            result_lines = []
            
            # 表头
            header_line = "| " + " | ".join(headers) + " |"
            result_lines.append(header_line)
            
            # 分隔线
            separator_line = "| " + " | ".join(["---"] * len(headers)) + " |"
            result_lines.append(separator_line)
            
            # 数据行（跳过表头和分隔符行）
            for i in range(separator_line_index + 1, len(lines)):
                line = lines[i].strip()
                if not line:
                    continue
                
                # 解析数据行
                row_values = [v.strip() for v in line.split('|') if v.strip() or len([v.strip() for v in line.split('|')]) <= len(headers)]
                
                # 确保行数据长度与表头匹配
                while len(row_values) < len(headers):
                    row_values.append("")
                row_values = row_values[:len(headers)]
                
                # 清理数据中可能影响表格的字符
                cleaned_values = []
                for value in row_values:
                    if value:
                        value = str(value).replace("|", "\\|").replace("\n", " ").replace("\r", "")
                    cleaned_values.append(value)
                
                row_line = "| " + " | ".join(cleaned_values) + " |"
                result_lines.append(row_line)
            
            return "\n".join(result_lines)
            
        except Exception as e:
            logger.warning(f"解析文本表格时出错：{e}，返回原始内容")
            return content

    async def cleanup(self):
        """清理MCP连接"""
        logger.info("正在清理 MCPToolManager 资源...")
        for server_id, stack in list(self.exit_stacks.items()):
            try:
                logger.info(f"正在关闭服务器 {server_id} 的连接...")
                await stack.aclose()
                logger.info(f"服务器 {server_id} 连接已关闭")
            except RuntimeError as e:
                if "cancel scope" in str(e):
                    logger.warning(f"服务器 {server_id} 清理时遇到异步上下文管理器问题：{e}")
                else:
                    logger.error(f"清理服务器 {server_id} 时出现运行时错误：{e}")
            except Exception as e:
                logger.error(f"清理服务器 {server_id} 时出错：{e}")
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
        logger.info("MCPToolManager 清理完成")

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用MCP工具"""
        if not self._initialized:
            await self.initialize()
            
        tool_info = self.tool_registry.get(tool_name)
        if not tool_info:
            logger.error(f"在 MCP 工具注册表中未找到工具 '{tool_name}'")
            logger.debug(f"可用工具列表：{list(self.tool_registry.keys())}")
            return {"status": "error", "output": f"未找到工具 '{tool_name}'"}

        server_id, _, _ = tool_info
        max_retries = 3
        
        for retry in range(max_retries):
            session = self.sessions.get(server_id)

            if not session:
                logger.warning(f"服务器 '{server_id}' 的会话不存在，尝试重新连接")
                try:
                    await self._reconnect_server(server_id)
                    session = self.sessions.get(server_id)
                except Exception as e:
                    logger.error(f"重新连接服务器 '{server_id}' 失败：{e}")
                    continue

            if not session:
                logger.error(f"无法建立到服务器 '{server_id}' 的连接")
                continue

            try:
                logger.debug(f"执行 MCP 工具 '{tool_name}'，参数：{arguments}")
                result = await session.call_tool(tool_name, arguments)
                
                if result and hasattr(result, 'content') and result.content:
                    content = result.content[0].text if result.content else "无结果"
                    logger.debug(f"MCP 工具 '{tool_name}' 执行成功")
                    
                    # 处理从MCP服务器返回的JSON字符串，避免双重序列化
                    processed_content = self._process_mcp_response(content, tool_name)
                    return {"status": "success", "output": processed_content}
                else:
                    logger.warning(f"MCP 工具 '{tool_name}' 返回空结果")
                    return {"status": "success", "output": "无结果"}
                    
            except Exception as e:
                error_msg = str(e) if e else "未知错误"
                logger.error(f"执行 MCP 工具 '{tool_name}' 失败 (尝试 {retry + 1}/{max_retries})：{error_msg}")
                logger.error(f"错误类型：{type(e).__name__}")
                if retry < max_retries - 1:
                    await asyncio.sleep(1)  # 重试前等待
                continue
        
        logger.error(f"经过 {max_retries} 次尝试后，执行 MCP 工具 '{tool_name}' 失败")
        return {"status": "error", "output": f"经过 {max_retries} 次尝试后执行工具 '{tool_name}' 失败"}

    async def _reconnect_server(self, server_id: str):
        """重新连接指定的MCP服务器"""
        try:
            # 清理旧连接
            if server_id in self.exit_stacks:
                try:
                    await self.exit_stacks[server_id].aclose()
                except:
                    pass
                del self.exit_stacks[server_id]
            if server_id in self.sessions:
                del self.sessions[server_id]
            
            # 从 server_id 获取 URL
            server_index = int(server_id.split('_')[-1])
            if server_index >= len(self.server_urls):
                raise ValueError(f"无效的服务器索引：{server_index}")
            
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
                self.tool_registry[tool.name] = (server_id, tool.description, tool.inputSchema)
            
            logger.info(f"成功重新连接到 MCP 服务器 {server_id}")
            
        except Exception as e:
            logger.error(f"重新连接到服务器 {server_id} 失败：{e}")
            # 确保清理失败的重连尝试
            if server_id in self.exit_stacks:
                try:
                    await self.exit_stacks[server_id].aclose()
                except:
                    pass
                del self.exit_stacks[server_id]
            if server_id in self.sessions:
                del self.sessions[server_id]
            raise

    def has_tool(self, tool_name: str) -> bool:
        """检查是否有指定工具"""
        return tool_name in self.tool_registry

    async def query_database(self, query: str) -> Dict[str, Any]:
        """直接查询数据库"""
        if not self.has_tool("query_database"):
            return {"status": "error", "output": "数据库查询工具不可用"}
        
        return await self.call_tool("query_database", {"query": query})

    async def get_table_schema(self, table_name: str) -> Dict[str, Any]:
        """获取表结构信息"""
        if not self.has_tool("query_database"):
            return {"status": "error", "output": "数据库查询工具不可用"}
        
        # 查询表结构
        query = f"""
        SELECT column_name, data_type, is_nullable, column_default 
        FROM information_schema.columns 
        WHERE table_name = '{table_name}' 
        ORDER BY ordinal_position
        """
        return await self.call_tool("query_database", {"query": query})

# 全局实例
mcp_tool_manager = MCPToolManager()

async def initialize_mcp_tool_manager():
    """初始化全局MCP工具管理器"""
    await mcp_tool_manager.initialize()

async def cleanup_mcp_tool_manager():
    """清理全局MCP工具管理器"""
    await mcp_tool_manager.cleanup()