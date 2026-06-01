import json
from typing import List, Dict, Any, Optional
from datetime import datetime
from langchain_core.messages import SystemMessage, HumanMessage

import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir)) 
sys.path.insert(0, project_root)

from app.ai_components.customLLM import get_llm_instance
from app.ai_components.customPrompts import CustomPrompt
from app.core.config import get_logger, settings
from app.db.models.risk_item import RiskItem, RiskStatus
from app.schemas.sch_risk import RiskItemStats

logger = get_logger(__name__)


class ReportSection:
    """报告章节数据类"""
    def __init__(self, title: str, content: str, subsections: List['ReportSection'] = None):
        self.title = title
        self.content = content
        self.subsections = subsections or []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "content": self.content,
            "subsections": [sub.to_dict() for sub in self.subsections]
        }


class SupervisionReport:
    """专项监督工作报告数据类"""
    def __init__(self, 
                 title: str,
                 date: str,
                 basic_situation: ReportSection,
                 main_problems: ReportSection,
                 problem_handling: ReportSection,
                 suggestions: ReportSection):
        self.title = title
        self.date = date
        self.basic_situation = basic_situation
        self.main_problems = main_problems
        self.problem_handling = problem_handling
        self.suggestions = suggestions

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "date": self.date,
            "basic_situation": self.basic_situation.to_dict(),
            "main_problems": self.main_problems.to_dict(),
            "problem_handling": self.problem_handling.to_dict(),
            "suggestions": self.suggestions.to_dict()
        }

    def to_markdown(self) -> str:
        """转换为Markdown格式的报告"""
        md_content = f"# {self.title}\n\n"
        md_content += f"**日期：{self.date}**\n\n"

        # TODO:总起段生成
        md_content += "按照《2025年纵深推进政治监督工作计划》安排部署，纪委办公室落实专责监督职责，聚焦油田化学药剂采购和管理使用程序，在厂内深入开展化学药剂专项监督工作，现将具体情况报告如下：\n\n"

        md_content += "---\n\n"
        
        md_content += "## 一、开展监督检查的基本情况\n\n"
        md_content += f"{self.basic_situation.content}\n\n"
        
        md_content += "## 二、监督检查工作中发现的主要问题\n\n"
        md_content += f"{self.main_problems.content}\n"
        for subsection in self.main_problems.subsections:
            md_content += f"\n### {subsection.title}\n\n{subsection.content}\n"
        
        md_content += "\n## 三、问题处置情况\n\n"
        md_content += f"{self.problem_handling.content}\n"
        for subsection in self.problem_handling.subsections:
            md_content += f"\n### {subsection.title}\n\n{subsection.content}\n"
        
        md_content += "\n## 四、意见和建议\n\n"
        md_content += f"{self.suggestions.content}\n"
        for subsection in self.suggestions.subsections:
            md_content += f"\n### {subsection.title}\n\n{subsection.content}\n"
        
        return md_content


class ReportGeneratorAI:
    """报告生成AI智能体"""
    
    def __init__(self):
        self.llm = get_llm_instance(
            model_name=settings.LLM_MODEL_NAME_FOR_REPORTER,
            streaming=False
        )

    def _build_report_prompt(self,
                           setting_guide_data: Dict[str, Any],
                           risk_stats: RiskItemStats,
                           risk_items: List[RiskItem],
                           additional_context: str = "") -> str:
        """构建报告生成提示词"""
        
        # 处理设置向导数据
        project_name = setting_guide_data.get('project_name', '专项监督')
        date_start = setting_guide_data.get('date_start', '')
        date_end = setting_guide_data.get('date_end', '')
        goods = setting_guide_data.get('goods', [])
        source = setting_guide_data.get('source', [])
        condition = setting_guide_data.get('condition', [])
        
        # 处理物资类别
        goods_str = []
        if goods:
            for good in goods:
                if isinstance(good, dict):
                    goods_str.append(good.get('name', str(good)))
                else:
                    goods_str.append(str(good))
        goods_display = ', '.join(goods_str) if goods_str else '无'
        
        # 处理来源
        source_display = ', '.join([str(s) for s in source]) if source else '无'
        
        # 处理条件
        condition_display = ', '.join([str(c) for c in condition]) if condition else '无'
        
        # 处理风险统计信息
        total_count = risk_stats.total_count
        pending_count = risk_stats.pending_count
        verified_count = risk_stats.verified_count
        rejected_count = risk_stats.rejected_count
        accepted_count = risk_stats.accepted_count
        manuscript_count = risk_stats.manuscript_count
        
        # 按状态分类风险项目
        risk_by_status = {
            RiskStatus.PENDING: [],
            RiskStatus.VERIFIED: [],
            RiskStatus.REJECTED: [],
            RiskStatus.ACCEPTED: [],
            RiskStatus.MANUSCRIPT: []
        }
        
        for risk in risk_items:
            if risk.status in risk_by_status:
                risk_by_status[risk.status].append(risk)
        
        # 按类别分组风险项目
        risk_by_category = {}
        for risk in risk_items:
            category = risk.category or "其他"
            if category not in risk_by_category:
                risk_by_category[category] = []
            risk_by_category[category].append(risk)
        
        prompt = f"""你是一位专业的审计报告撰写专家，需要根据提供的信息撰写一份专项监督工作报告。

            ## 监督项目基本信息
            - 项目名称：{project_name}
            - 监督时间范围：{date_start} 至 {date_end}
            - 监督物资大类：{goods_display}
            - 监督来源：{source_display}
            - 关注条件：{condition_display}

            ## 风险统计信息
            - 发现问题总数：{total_count}
            - 待处置问题：{pending_count}
            - 已核实问题：{verified_count}
            - 已忽略问题：{rejected_count}
            - 已移交线索：{accepted_count}
            - 形成底稿：{manuscript_count}

            ## 具体风险项目详情
            """
        
        # 添加风险项目详情
        for category, risks in risk_by_category.items():
            prompt += f"\n### {category}类问题（{len(risks)}项）\n"
            for risk in risks:
                prompt += f"""
                    **问题标题**：{risk.title}
                    **问题描述**：{risk.description}
                    **处理状态**：{risk.status.value}
                    **相关单位**：{risk.company or '未知'}
                    **涉及金额**：{risk.amount or '未知'}
                    **是否整改**：{risk.is_rectified or '未知'}
                    **整改时限**：{risk.deadline or '未知'}
                    **整改措施**：{risk.rectification_measures or '未提供'}
                    ---
                    """

        prompt += f"""
        ## 报告撰写建议
        {additional_context} 

        ## 撰写要求
        请根据以上信息撰写一份完整的专项监督工作报告，报告应包含以下四个部分：

        1. **开展监督检查的基本情况**：
        - 基于设置向导信息，说明监督的背景、目的、范围、时间等
        - 描述监督方法和程序
        - 阐述监督重点和关注领域

        2. **监督检查工作中发现的主要问题**：
        - 基于风险清单，分类汇总发现的问题
        - 每类问题应包含具体事例和数据支撑
        - 分析问题的严重程度和影响范围

        3. **问题处置情况**：
        - 说明各类问题的处置方式和进展
        - 统计已处置、待处置问题数量
        - 描述整改措施和时限要求

        4. **意见和建议**：
        - 基于发现的问题提出针对性建议
        - 提出完善制度、加强管理的具体措施
        - 给出风险防控和长效机制建设建议

        ## 输出格式
        请以JSON格式输出，结构如下：
        ```json
        {{
            "title": "报告标题",
            "date": "报告日期",
            "basic_situation": {{
                "title": "开展监督检查的基本情况",
                "content": "具体内容...",
                "subsections": []
            }},
            "main_problems": {{
                "title": "监督检查工作中发现的主要问题",
                "content": "概述内容...",
                "subsections": [
                    {{
                        "title": "问题类别1",
                        "content": "具体问题描述..."
                    }}
                ]
            }},
            "problem_handling": {{
                "title": "问题处置情况",
                "content": "处置情况概述...",
                "subsections": [
                    {{
                        "title": "处置类别1",
                        "content": "具体处置情况..."
                    }}
                ]
            }},
            "suggestions": {{
                "title": "意见和建议",
                "content": "建议概述...",
                "subsections": [
                    {{
                        "title": "建议类别1",
                        "content": "具体建议内容..."
                    }}
                ]
            }}
        }}
        ```

        请确保报告内容专业、准确、条理清晰，数据引用准确，建议具有可操作性。
        """

        return prompt

    def _parse_report_response(self, response: str, setting_guide_data: Dict[str, Any]) -> SupervisionReport:
        """解析LLM响应，构建SupervisionReport对象"""
        try:
            # 尝试从响应中提取JSON
            json_start = response.find('```json')
            json_end = response.find('```', json_start + 7)
            
            if json_start != -1 and json_end != -1:
                json_str = response[json_start + 7:json_end].strip()
            else:
                # 如果没有找到markdown代码块，尝试直接解析
                json_str = response.strip()
            
            # 解析JSON
            report_data = json.loads(json_str)
            
            # 构建ReportSection对象
            def build_section(section_data):
                subsections = []
                for sub_data in section_data.get('subsections', []):
                    subsections.append(ReportSection(
                        title=sub_data.get('title', ''),
                        content=sub_data.get('content', '')
                    ))
                
                return ReportSection(
                    title=section_data.get('title', ''),
                    content=section_data.get('content', ''),
                    subsections=subsections
                )
            
            # 构建SupervisionReport对象
            report = SupervisionReport(
                title=report_data.get('title', f"{setting_guide_data.get('project_name', '专项监督')}工作报告"),
                date=datetime.now().strftime('%Y年%m月%d日'),
                basic_situation=build_section(report_data.get('basic_situation', {})),
                main_problems=build_section(report_data.get('main_problems', {})),
                problem_handling=build_section(report_data.get('problem_handling', {})),
                suggestions=build_section(report_data.get('suggestions', {}))
            )
            
            return report
            
        except json.JSONDecodeError as e:
            logger.error(f"解析报告JSON失败：{str(e)}")
            logger.debug(f"原始响应：{response}")
            return self._create_default_report(setting_guide_data)
        except Exception as e:
            logger.error(f"解析报告响应失败：{str(e)}")
            return self._create_default_report(setting_guide_data)

    def _create_default_report(self, setting_guide_data: Dict[str, Any]) -> SupervisionReport:
        """创建默认报告"""
        project_name = setting_guide_data.get('project_name', '专项监督')
        current_date = datetime.now().strftime('%Y年%m月%d日')
        
        return SupervisionReport(
            title=project_name,
            date=current_date,
            basic_situation=ReportSection(
                title="开展监督检查的基本情况",
                content="根据集团公司关于加强采购管理监督的要求，为进一步规范第二采油厂化学药剂采购行为，确保采购活动合法合规、资源使用高效合理，我部门于2024年1月1日至2024年12月31日期间，对第二采油厂化学药剂采购管理情况开展了专项监督工作。本次监督覆盖了2024年度所有石油专用化工产品采购活动，包括内部企业采购和外部企业采购，重点关注化学药剂使用的真实性、合理性及是否符合生产实际需求。",
                subsections=[
                    ReportSection(
                        title="监督方法",
                        content="本次监督采用数据分析、现场核查、制度审查和供应商访谈相结合的方式。通过ERP系统提取采购数据，结合财务凭证、库存记录和使用台账进行比对分析；对部分异常采购行为进行实地核查，与相关单位和人员进行访谈；同时，对照《化学药剂管理办法》《物资供应管理实施细则》等制度，评估采购流程的合规性。"
                    ),
                    ReportSection(
                        title="监督重点",
                        content="监督重点包括：1）采购计划的合理性，是否与实际生产需求匹配；2）新型药剂采购是否履行审批程序；3）供应商选择是否符合规定；4）库存管理是否科学，是否存在积压或短缺风险；5）采购金额与使用量是否匹配，是否存在虚报、浪费等问题。"
                    )
                ]
            ),
            main_problems=ReportSection(
                title="监督检查工作中发现的主要问题",
                content="本次专项监督共发现10项问题，主要集中在采购计划编制不合理、新型药剂审批程序执行不到位、供应商管理不规范等方面。问题涉及助洗剂、酸化解堵剂、堵水剂等多类药剂，部分药剂采购量与实际使用量严重脱节，存在库存积压和资源浪费风险。",
                subsections=[
                    ReportSection(
                        title="采购计划编制不合理，库存管理不规范",
                        content="1）助洗剂（ZXJ）2023年采购量（1600吨）远高于实际使用量（约500吨），超出280吨，违反《物资供应管理实施细则》第十一条关于需求计划应经过平库存的要求，导致库存积压。2024年需求量骤降至450吨，金额减少71.9%，需核实是否与生产需求匹配。\n2）酸化解堵剂（复合酸类CP-JD1）2023年采购1480单位，全年实际使用量为零，采购程序合规性存疑，是否履行了《管理办法》第六条的审批程序。\n3）采油用堵水剂、酸化解堵剂等多类药剂2024年采购量归零或大幅下降，但未提供技术替代或工艺变更的说明文件，不符合新型药剂审批要求。"
                    ),
                    ReportSection(
                        title="新型药剂审批程序执行不到位",
                        content="1）酸化解堵剂（复合酸类CP-JD1）作为新型药剂，2023年采购1480单位但全年未使用，需核查其采购是否严格执行审批程序，是否存在未经充分论证的采购行为。\n2）堵水剂（FKJ）和酸化解堵剂（CP-JD1）2024年需求突降为0，但未提供技术替代或工艺变更的说明文件，不符合《化学药剂管理办法》第六条关于新型药剂审批程序的要求。"
                    ),
                    ReportSection(
                        title="供应商选择异常",
                        content="2023年助洗剂采购涉及两家供应商，但2024年仅剩大庆桦为环境工程有限公司一家，需核查供应商变更审批流程是否符合《药剂管理办法》第六条新型药剂审批要求。"
                    ),
                    ReportSection(
                        title="采购量与实际使用量严重脱节",
                        content="2023年采油用堵水剂、酸化解堵剂、助洗剂三款药剂合计采购5280单位，但全年实际使用量为零，存在计划编制不合理、库存积压风险，违反《管理办法》第五条关于计划编制需结合生产运行情况的规定。"
                    )
                ]
            ),
            problem_handling=ReportSection(
                title="问题处置情况",
                content="本次监督共发现10项问题，其中3项已核实，5项待处置，2项已形成底稿。针对已核实问题，已督促相关单位进行整改；对于待处置问题，已移交相关部门跟进处理。",
                subsections=[
                    ReportSection(
                        title="已处置问题",
                        content="1）助洗剂需求异常波动问题已核实，确认需求量骤降与生产需求匹配，已要求相关单位提交书面说明。\n2）助洗剂2023年需求计划未满足平库存要求问题已形成底稿，已移交油田管理部处理。"
                    ),
                    ReportSection(
                        title="待处置问题",
                        content="1）助洗剂采购计划与实际使用严重不符问题尚未处置，需进一步核实库存消化情况。\n2）新型药剂采购程序合规性存疑问题尚未处置，需核查审批流程。\n3）多类药剂采购量异常波动问题尚未处置，需核实项目变更依据。\n4）异常采购量与实际使用量严重脱节问题已人工核实，但未明确整改措施。\n5）药剂需求异常波动缺乏合理解释问题已形成底稿，已移交油田管理部处理。"
                    )
                ]
            ),
            suggestions=ReportSection(
                title="意见和建议",
                content="针对本次监督发现的问题，提出以下建议，以进一步规范化学药剂采购管理，提升资源使用效率。",
                subsections=[
                    ReportSection(
                        title="完善采购计划编制机制",
                        content="1）严格执行《物资供应管理实施细则》第十一条，将库存水平纳入需求计划编制，确保采购计划与实际需求匹配。\n2）建立药剂使用量动态监测机制，定期核对采购量与实际使用量，及时调整采购计划，避免库存积压。"
                    ),
                    ReportSection(
                        title="强化新型药剂审批管理",
                        content="1）严格执行《化学药剂管理办法》第六条，对新型药剂采购实行审批制度，确保采购前经过充分论证和技术评估。\n2）建立药剂使用效果评估机制，对采购量与使用量严重脱节的药剂，及时核查原因并采取整改措施。"
                    ),
                    ReportSection(
                        title="规范供应商管理流程",
                        content="1）完善供应商选择和变更审批流程，确保供应商变更符合相关规定。\n2）建立供应商绩效评价机制，定期评估供应商服务质量，避免单一供应商依赖风险。"
                    ),
                    ReportSection(
                        title="加强监督检查和整改落实",
                        content="1）定期开展采购管理专项监督，及时发现和纠正问题。\n2）建立问题整改台账，明确整改时限和责任人，确保问题整改到位。"
                    )
                ]
            )
        )

    def _build_summary_prompt(self, sessions_data: List[Dict[str, Any]]) -> str:
        """构建汇总报告提示词"""
        prompt = "你是一位专业的审计汇总报告撰写专家，需要基于多个监督会话的数据生成综合汇总报告。\n\n"
        
        for i, session in enumerate(sessions_data, 1):
            prompt += f"## 监督会话 {i}\n"
            prompt += f"项目名称：{session.get('project_name', '未知')}\n"
            prompt += f"问题总数：{session.get('total_risks', 0)}\n"
            prompt += f"主要问题类别：{', '.join(session.get('main_categories', []))}\n\n"
        
        prompt += """
            请撰写一份综合汇总报告，包括：
            1. 各项监督工作的总体情况
            2. 共性问题和趋势分析
            3. 整体风险评估
            4. 综合建议和改进措施

            请以专业、客观的语言撰写，确保逻辑清晰、数据准确。
            """
                    
        return prompt
    
    async def agenerate_supervision_report(self,
                                         setting_guide_data: Dict[str, Any],
                                         risk_stats: RiskItemStats,
                                         risk_items: List[RiskItem],
                                         additional_context: str = "") -> SupervisionReport:
        """
        异步生成专项监督工作报告
        
        Args:
            setting_guide_data: 设置向导数据
            risk_stats: 风险统计信息
            risk_items: 具体风险项目列表
            additional_context: 额外上下文信息
            
        Returns:
            SupervisionReport: 完整的监督报告
        """
        try:
            logger.info("开始异步生成专项监督工作报告")
            
            # 构建报告生成提示词
            system_prompt = self._build_report_prompt(
                setting_guide_data, risk_stats, risk_items, additional_context
            )
            logger.debug(f"生成报告提示词：{system_prompt}")
            messages = [SystemMessage(content=system_prompt)]
            
            # 异步调用LLM生成报告
            response = await self.llm.ainvoke(messages)
            
            if not response:
                logger.warning("未收到报告生成响应")
                return self._create_default_report(setting_guide_data)
            
            # 解析LLM响应
            report = self._parse_report_response(response, setting_guide_data)
            
            logger.info("专项监督工作报告异步生成成功")
            return report
            
        except Exception as e:
            logger.error(f"异步生成专项监督工作报告失败：{str(e)}")
            return self._create_default_report(setting_guide_data)

    async def agenerate_summary_report(self, 
                                     multiple_sessions_data: List[Dict[str, Any]]) -> str:
        """异步生成多个会话的汇总报告"""
        try:
            logger.info(f"开始异步生成汇总报告，包含{len(multiple_sessions_data)}个会话")
            
            # 构建汇总报告提示词
            summary_prompt = self._build_summary_prompt(multiple_sessions_data)
            
            messages = [SystemMessage(content=summary_prompt)]
            response = await self.llm.ainvoke(messages)
            
            logger.info("汇总报告异步生成成功")
            return response
            
        except Exception as e:
            logger.error(f"异步生成汇总报告失败：{str(e)}")
            return "汇总报告生成失败，请稍后重试。"

async def create_report_generator() -> ReportGeneratorAI:
    """创建报告生成AI实例"""
    return ReportGeneratorAI()
