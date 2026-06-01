"""
AI组件模块

本模块包含智能审查应用程序的AI相关组件，
提供全面的人工智能能力，包括：

组件：
- SiliconFlow集成的自定义LLM实现
- 用于语义分析的自定义嵌入模型
- 各种AI任务的提示词模板
- 文档内容提取和分析工具
- 规章制度合规性检查和摘要
- 审查计划和任务组织
- 监督工作报告生成

功能特性：
- 多模型LLM支持（DeepSeek-V3、Qwen等）
- 流式和非流式推理模式
- OpenAI兼容的工具调用支持
- 向量嵌入能力
- 不同审查场景的专用提示词
- 文档格式支持（.docx、.doc）
- 自动化审查计划和执行
- 专业报告生成
- 内容摘要和风险评估
"""

from .customLLM import SiliconFlowLLM, get_llm_instance, create_mcp_tools_from_response
from .customEmbedding import SiliconFlowEmbedding, get_embedding_instance
from .customPrompts import CustomPrompt
from .customUtils import (
    JSONExtractor
)
from .regulation_extractor_ai import RegulationExtractorAI
from .mcp_tool_manager import MCPToolManager, mcp_tool_manager, initialize_mcp_tool_manager, cleanup_mcp_tool_manager
from .report_generator_ai import (
    ReportGeneratorAI, 
    SupervisionReport, 
    ReportSection, 
    create_report_generator
)
# LangGraph审查工作流模块
from .langgraph_audit import (
    AuditWorkflow,
    AuditPlannerAI,
    AuditExecutorAI,
    AuditUpdaterAI,
    AuditSummarizerAI,
    StreamEventType,
    StreamEvent,
    buffered_stream_callback
)

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

__all__ = [
    # LLM实现
    "SiliconFlowLLM",
    "get_llm_instance",
    "create_mcp_tools_from_response",
    
    # 嵌入实现
    "SiliconFlowEmbedding", 
    "get_embedding_instance",
    
    # 提示词管理
    "CustomPrompt",
    
    # 通用工具
    "JSONExtractor",
    
    # AI服务组件
    "RegulationExtractorAI",
    "ReportGeneratorAI",
    
    # LangGraph审查工作流
    "AuditWorkflow",
    "AuditPlannerAI",
    "AuditExecutorAI",
    "AuditUpdaterAI",
    "AuditSummarizerAI",
    
    # 数据模型
    "SupervisionReport",
    "ReportSection",
    
    # 流式事件
    "StreamEventType",
    "StreamEvent",
    "buffered_stream_callback",

    # 工厂函数
    "create_report_generator",
    
    # MCP工具管理
    "MCPToolManager",
    "mcp_tool_manager",
    "initialize_mcp_tool_manager",
    "cleanup_mcp_tool_manager",
]

# AI组件元数据
AI_INFO = {
    "version": __version__,
    "llm_providers": ["SiliconFlow"],
    "supported_models": [
        "Pro/deepseek-ai/DeepSeek-V3",
        "Qwen/Qwen2.5-32B-Instruct",
        "Pro/Qwen/Qwen2.5-72B-Instruct"
    ],
    "embedding_models": [
        "Pro/BAAI/bge-m3",
        "BAAI/bge-large-zh-v1.5"
    ],
    "capabilities": [
        "content_extraction",
        "document_summarization", 
        "regulation_analysis",
        "risk_assessment",
        "audit_planning",
        "report_generation",
        "semantic_search",
        "tool_calling"
    ],
    "prompt_types": [
        "AUDIT_MASTER_CUSTOM_TOOLCALL",
        "AUDIT_MASTER_OPENAI_TOOLCALL", 
        "REGULATION_EXTRACTOR",
        "AUDIT_PLANNER",
        "USER_CUSTOM"
    ],
    "document_formats": [".docx", ".doc"],
    "features": {
        "streaming_support": True,
        "async_support": True,
        "tool_calling": True,
        "batch_processing": True,
        "error_handling": True,
        "logging": True
    },
    "ai_services": {
        "regulation_extraction": {
            "description": "从规章制度文档中提取相关条目",
            "input_formats": [".docx", ".doc"],
            "capabilities": ["content_parsing", "topic_filtering", "text_extraction"]
        },
        "audit_planning": {
            "description": "基于审查主题生成详细的审查计划",
            "features": ["risk_assessment", "step_planning", "priority_assignment"],
            "output": "structured_plan"
        },
        "report_generation": {
            "description": "生成专业的监督工作报告",
            "formats": ["markdown", "json", "structured_text"],
            "sections": ["basic_situation", "main_problems", "problem_handling", "suggestions"]
        }
    },
    "integrations": {
        "database": "PostgreSQL",
        "mcp_tools": True,
        "langchain": True,
        "async_frameworks": ["asyncio", "aiohttp"]
    }
}