"""
智能审查应用程序

一个用于智能数据审查和风险分析的综合系统，
具有AI驱动的文档处理、规章制度合规性检查
和交互式对话界面功能。

主要功能：
- 用户认证和会话管理
- 文档上传和处理（规章制度、数据集）
- AI驱动的内容提取和摘要
- 风险评估和管理
- 通过MCP（模型上下文协议）的交互式AI对话
- 实时数据分析和查询

技术依赖：
- FastAPI 作为 REST API 框架
- SQLAlchemy 作为数据库 ORM
- PostgreSQL 作为数据存储
- LangChain 作为 AI 模型集成
- MCP 作为 AI 工具调用能力
"""

from app.main import app
from app.core.config import settings, get_logger

# 版本信息
__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"
__title__ = "智能审查系统"
__description__ = "智能数据审查与风险分析系统"

# 应用程序元数据
__all__ = [
    "app",
    "settings", 
    "get_logger",
    "__version__",
    "__author__",
    "__title__",
    "__description__",
]

# 应用程序信息，供外部访问
APP_INFO = {
    "name": __title__,
    "version": __version__,
    "description": __description__,
    "author": __author__,
    "api_version": "v1",
    "docs_url": "/docs",
    "redoc_url": "/redoc",
}