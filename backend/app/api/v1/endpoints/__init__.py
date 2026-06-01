"""
智能审查应用程序API v1端点包

本包包含API版本1的所有端点模块：
- auth: 认证和用户管理端点
- review_sessions: 审查会话CRUD操作
- files: 文件上传、下载和管理端点
- risks: 风险项管理端点
- conversations: 聊天对话和消息端点
- knowledge: 知识库管理端点
- audit_planner: 审查计划AI服务端点
- report: 报告生成端点
"""

from . import auth
from . import review_sessions
from . import files
from . import risks
from . import conversations
from . import knowledge
from . import audit_planner
from . import report

__all__ = [
    "auth",
    "review_sessions",
    "files", 
    "risks",
    "conversations",
    "knowledge",
    "audit_planner",
    "report"
]

# 端点版本信息
__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

ENDPOINT_INFO = {
    "auth": "用户认证和授权相关端点",
    "review_sessions": "审查会话管理端点", 
    "files": "文件上传下载和管理端点",
    "risks": "风险点管理端点",
    "conversations": "AI对话和消息处理端点",
    "knowledge": "知识库管理端点",
    "audit_planner": "审查计划AI服务端点",
    "report": "报告生成端点"
}