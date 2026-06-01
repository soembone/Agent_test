"""
审查计划AI - 负责生成详细的审查计划和步骤
"""
import json
import re
import asyncio
from typing import List, Dict, Any, Optional
from langchain_core.messages import SystemMessage, HumanMessage

from app.ai_components.customLLM import get_llm_instance
from app.ai_components.customPrompts import CustomPrompt
from app.ai_components.customUtils import JSONExtractor
from app.ai_components.mcp_tool_manager import mcp_tool_manager
from app.core.config import get_logger, settings
from app.schemas.sch_langgraph_audit import AuditPlanSchema, AuditPlanStepSchema

logger = get_logger(__name__)


class AuditPlannerAI:
    """审查任务规划AI服务"""
    
    def __init__(self):
        self.llm = get_llm_instance(
            model_name=settings.LLM_MODEL_NAME_FOR_PLANNER, 
            streaming=False
        )

    def _extract_table_names_from_schema(self, schema_info: str) -> List[str]:
        """从schema信息中提取表名"""
        table_names = []
        
        # 使用正则表达式提取表名
        create_table_pattern = r'CREATE TABLE\s+(?:IF NOT EXISTS\s+)?([a-zA-Z_][a-zA-Z0-9_]*)\s*(?:--|\()'
        matches = re.findall(create_table_pattern, schema_info, re.IGNORECASE)
        table_names.extend(matches)
        
        # 去重并返回
        return list(set(table_names))

    async def _query_table_samples(self, table_names: List[str], sample_limit: int = 3) -> Dict[str, Any]:
        """查询数据表样本"""
        samples_data = {}
        
        try:
            # 确保MCP工具管理器已初始化
            if not mcp_tool_manager._initialized:
                await mcp_tool_manager.initialize()
            
            for table_name in table_names[:10]:  # 限制查询表的数量
                try:
                    # 构建查询SQL
                    sample_query = f"SELECT * FROM {table_name} LIMIT {sample_limit}"
                    
                    # 执行查询
                    result = await mcp_tool_manager.call_tool("query_database", {
                        "query": sample_query,
                        "thoughts": f"获取 {table_name} 表的样本数据用于规划分析"
                    })
                    
                    # 检查MCP工具调用是否成功
                    if result.get("status") == "success":
                        samples_data[table_name] = {
                            "sample_data": result.get("output", "无结果")
                        }
                        logger.info(f"成功获取表 {table_name} 的样本数据")
                    else:
                        error_msg = result.get("output", "未知错误")
                        logger.warning(f"获取表 {table_name} 样本数据失败：{error_msg}")
                        samples_data[table_name] = {
                            "sample_data": f"查询失败：{error_msg}"
                        }
                    
                except Exception as e:
                    logger.warning(f"获取表 {table_name} 样本数据异常：{str(e)}")
                    samples_data[table_name] = {
                        "sample_data": f"查询异常：{str(e)}"
                    }
                    
        except Exception as e:
            logger.error(f"查询样本数据过程中发生错误：{str(e)}")
            
        return samples_data

    def _format_sample_data_for_prompt(self, samples_data: Dict[str, Any]) -> str:
        """格式化样本数据用于提示词"""
        if not samples_data:
            return "无可用样本数据"
        
        formatted_data = []
        for table_name, sample_info in samples_data.items():
            formatted_data.append(f"表名: {table_name}")
            formatted_data.append(f"前3条样本数据: {str(sample_info.get('sample_data', ''))}")
        
        return "\n".join(formatted_data)

    async def create_audit_plan(self, 
        topic: str, 
        regulations_summary: str, 
        user_requirements: str,
        schema_info: str,
        additional_context: str = ""
    ) -> AuditPlanSchema:
        """
        创建审查计划
        
        Args:
            topic: 审查主题
            regulations_summary: 相关规章制度摘要
            user_requirements: 用户需求和关注点
            schema_info: 数据库表结构信息
            additional_context: 额外的上下文信息
            
        Returns:
            AuditPlanSchema: 详细的审查计划
        """
        try:
            logger.info(f"开始创建审查计划: {topic}")
            
            # 提取表名并查询样本数据
            table_names = self._extract_table_names_from_schema(schema_info)
            logger.info(f"从schema中提取到 {len(table_names)} 个表")
            
            sample_data = await self._query_table_samples(table_names)
            formatted_sample_data = self._format_sample_data_for_prompt(sample_data)
            
            # 构建规划提示词
            planning_prompt = self._build_planning_prompt(
                topic, regulations_summary, user_requirements, 
                schema_info, formatted_sample_data, additional_context
            )
            
            # 调用LLM生成计划
            messages = [
                SystemMessage(content=planning_prompt)
            ]
            
            logger.info("正在调用LLM生成审查计划...")
            response = await self.llm.ainvoke(messages)

            print(response)
            
            # 解析LLM响应并构建AuditPlanSchema对象
            audit_plan = self._parse_llm_response(response, topic)
            
            logger.info(f"审查计划创建完成: {len(audit_plan.steps)} 个步骤")
            return audit_plan
            
        except Exception as e:
            logger.error(f"创建审查计划失败：{str(e)}")

    def _build_planning_prompt(self, topic: str, regulations_summary: str,
        user_requirements: str, schema_info: str,
        sample_data: str, additional_context: str = ""
    ) -> str:
        """构建审查计划提示词"""
        
        prompt = CustomPrompt.AUDIT_PLANNER.value.format(
            topic=topic,
            regulations_summary=regulations_summary,
            user_requirements=user_requirements,
            schema_info=schema_info,
            sample_data=sample_data,
            additional_context=additional_context
        )

        return prompt

    def _parse_llm_response(self, response: str, topic: str) -> AuditPlanSchema:
        """解析LLM响应，构建AuditPlanSchema对象"""
        try:
            # 使用通用JSON提取器解析响应
            plan_json = JSONExtractor.extract_json_from_response(response)
            
            if not plan_json:
                logger.warning("无法从LLM响应中提取有效的JSON计划，使用默认计划")
                raise ValueError("无效的LLM响应")

            # 构建AuditPlanStepSchema对象列表
            steps = []
            for step_data in plan_json.get("steps", []):
                step = AuditPlanStepSchema(
                    step_number=step_data.get("step_number", 1),
                    title=step_data.get("title", "未知步骤"),
                    description=step_data.get("description", ""),
                    priority=step_data.get("priority", "中"),
                    expected_risks=step_data.get("expected_risks", []),
                    audit_directions=step_data.get("audit_directions", []),
                    completed=step_data.get("completed", False)
                )
                steps.append(step)
            
            # 创建AuditPlanSchema对象
            audit_plan = AuditPlanSchema(
                topic=plan_json.get("topic", topic),
                overview=plan_json.get("overview", ""),
                steps=steps,
                key_focus_areas=plan_json.get("key_focus_areas", [])
            )
            
            logger.info(f"成功解析审查计划: {len(steps)} 个步骤")
            return audit_plan
            
        except json.JSONDecodeError as e:
            logger.error(f"解析LLM响应JSON失败：{str(e)}")
        except Exception as e:
            logger.error(f"解析LLM响应失败：{str(e)}")
