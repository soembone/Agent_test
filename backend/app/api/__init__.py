"""
智能审查应用程序API包

本包包含所有API相关模块，包括版本化端点、
依赖项和路由配置。

支持的API版本：
- v1: 当前稳定版本，具有完整功能支持

可用端点：
- 认证: 用户登录、注册、令牌管理
- 审查会话: 审查会话的CRUD操作
- 文件: 文档和数据集的上传、下载、预览
- 风险: 风险项管理和评估
- 对话: AI驱动的聊天和分析
- 知识库: 知识管理和检索
- 设置向导: 系统配置和设置
- 审查计划: AI审查计划生成
- 报告生成: 监督工作报告生成
"""

from app.api.v1 import api_router

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

__all__ = [
    "api_router",
]

# API元数据
API_INFO = {
    "current_version": "v1",
    "supported_versions": ["v1"],
    "base_path": "/api",
    "documentation": {
        "swagger": "/docs",
        "redoc": "/redoc"
    },
    "description": "智能审查系统REST API"
}