"""
AI组件通用工具模块
"""
import json
import re
import time
from typing import Dict, Any, List, Optional, Union
from app.core.config import get_logger

logger = get_logger(__name__)


class JSONExtractor:
    """JSON提取器 - 从LLM响应中提取JSON内容的通用工具"""
    
    @staticmethod
    def extract_json_from_response(response_text: str) -> Optional[Dict[str, Any]]:
        """
        从LLM响应中提取JSON块
        
        Args:
            response_text: LLM的响应文本
            
        Returns:
            解析后的JSON字典，如果解析失败则返回None
        """
        try:
            # 去除首尾空白
            response_text = response_text.strip()
            
            # 方法1: 尝试匹配```json...```代码块
            json_pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
            match = re.search(json_pattern, response_text, re.DOTALL | re.IGNORECASE)
            
            if match:
                json_str = match.group(1).strip()
                # 使用ensure_ascii=False确保中文字符正确处理
                parsed_json = json.loads(json_str)
                return parsed_json
            
            # 如果都没找到，返回None
            logger.warning("无法从响应中提取有效的JSON内容")
            return None
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败：{str(e)}")
            return None
        except Exception as e:
            logger.error(f"提取JSON时发生错误：{str(e)}")
            return None
    
    @staticmethod
    def extract_json_blocks_from_response(response_text: str) -> List[Dict[str, Any]]:
        """
        从LLM响应中提取多个JSON块
        
        Args:
            response_text: LLM的响应文本
            
        Returns:
            解析后的JSON字典列表
        """
        json_blocks = []
        
        try:
            # 查找所有```json...```代码块
            json_pattern = r'```(?:json)?\s*(\{[\s\S]*?\})\s*```'
            matches = re.findall(json_pattern, response_text, re.DOTALL | re.IGNORECASE)
            
            for match in matches:
                try:
                    # 确保中文字符正确处理
                    json_obj = json.loads(match.strip())
                    json_blocks.append(json_obj)
                except json.JSONDecodeError as e:
                    logger.warning(f"解析JSON块失败: {e}")
                    continue
            
            return json_blocks
            
        except Exception as e:
            logger.error(f"提取JSON块时发生错误：{str(e)}")
            return []
    
    @staticmethod
    def extract_tool_calls_from_response(response_text: str) -> List[Dict[str, Any]]:
        """
        从LLM响应中提取工具调用
        
        根据customPrompts中定义的标准格式：
        {
            "tool_calls": [
                {
                    "name": "工具名称",
                    "arguments": {"参数名": "参数值"},
                    "thoughts": "使用工具的意图"
                }
            ]
        }
        
        Args:
            response_text: LLM的响应文本
            
        Returns:
            工具调用列表，格式为 {"tool_name": "xxx", "arguments": {...}, "thoughts": "xxx"}
        """
        tool_calls = []
        
        try:
            # 查找JSON格式的工具调用
            json_blocks = JSONExtractor.extract_json_blocks_from_response(response_text)
            
            for json_obj in json_blocks:
                # 检查是否包含tool_calls字段
                if "tool_calls" in json_obj and isinstance(json_obj["tool_calls"], list):
                    for tool_call in json_obj["tool_calls"]:
                        # 验证必需字段
                        if isinstance(tool_call, dict) and "name" in tool_call and "arguments" in tool_call:
                            # 标准化为统一格式
                            normalized_call = {
                                "tool_name": tool_call["name"],
                                "arguments": tool_call["arguments"],
                                "thoughts": tool_call.get("thoughts", "")  # thoughts是可选的
                            }
                            tool_calls.append(normalized_call)
                            logger.info(f"成功解析工具调用: {tool_call['name']}")
                        else:
                            logger.warning(f"工具调用格式不正确，缺少必需字段: {tool_call}")
                else:
                    logger.debug("JSON块中未找到tool_calls字段")
            
            logger.info(f"共提取到 {len(tool_calls)} 个工具调用")
            return tool_calls
            
        except Exception as e:
            logger.error(f"提取工具调用失败：{str(e)}")
            return []

