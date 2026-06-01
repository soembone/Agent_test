"""
智能审查应用程序MCP（模型上下文协议）服务器包

本包为智能审查应用程序提供MCP服务器功能，
通过服务器发送事件（SSE）传输处理数据库查询和工具调用，
实现实时AI驱动的数据分析和交互。

组件：
- 基于SSE的MCP服务器实现
- PostgreSQL数据库查询工具
- 风险管理工具
- 与AI客户端的实时通信

功能特性：
- 服务器发送事件（SSE）传输协议
- PostgreSQL数据库集成
- AI代理的工具调用能力
- 异步/等待支持，用于并发操作
- 错误处理和日志记录
"""

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

# MCP服务器元数据
MCP_INFO = {
    "protocol": "模型上下文协议",
    "transport": "服务器发送事件 (SSE)",
    "server_name": "MCP-toolcall-sse-server",
    "default_port": 18080,
    "database_support": ["PostgreSQL"],
    "tools": [
        "query_database",
        "add_risk"
    ],
    "async_support": True,
    "description": "AI工具调用和数据库查询的MCP服务器",
    "features": {
        "real_time_communication": True,
        "database_integration": True,
        "tool_calling": True,
        "error_handling": True,
        "logging": True
    }
}

__all__ = [
    "MCP_INFO",
]