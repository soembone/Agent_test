"""
智能审查应用程序服务模块

本模块提供业务逻辑服务，包括：
- 文件处理和数据集管理，支持Excel/CSV格式
- AI驱动的文档分析和内容提取
- MCP（模型上下文协议）客户端服务，用于工具调用
- 数据库集成，用于处理数据存储
- 统计分析和图表生成服务

服务分类：
- 文件服务：数据集处理、规章制度文档处理
- AI服务：内容提取、摘要、分析
- MCP服务：实时AI工具调用和数据库查询
- 集成服务：跨服务通信和协调
"""

from .file_service import file_service
from .mcp_client_service import MCPClientService
from .knowledge_processor import KnowledgeProcessor
from .knowledge_service import knowledge_service

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

__all__ = [
    # 文件处理服务
    "file_service",
    
    # MCP客户端服务
    "MCPClientService",

    # 知识处理和服务
    "KnowledgeProcessor",
    "knowledge_service"
    
]

# 服务元数据
SERVICE_INFO = {
    "file_processing": {
        "supported_formats": ["xlsx", "xls", "csv", "docx", "doc"],
        "max_file_size": "100MB",
        "ai_extraction": True,
        "description": "文件处理和数据集管理服务"
    },
    "mcp_integration": {
        "protocol_version": "1.0",
        "transport": "SSE", 
        "tools_available": ["query_database", "add_risk"],
        "description": "模型上下文协议集成服务"
    },
    "ai_capabilities": {
        "content_extraction": True,
        "summarization": True,
        "risk_analysis": True,
        "description": "AI驱动的内容分析能力"
    }
}