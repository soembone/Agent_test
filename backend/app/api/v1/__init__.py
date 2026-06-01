"""
智能审查应用程序API v1包

本包包含API版本1的端点，包括：
- 认证端点
- 审查会话管理
- 文件上传和管理
- 风险管理
- 对话处理
- 知识库管理
- 审查计划服务
- 报告生成服务
"""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth, review_sessions, 
    files, risks, conversations, 
    knowledge,
    audit_planner, report, langgraph_audit,
    smart_analysis
)

# 创建主路由器
api_router = APIRouter()

# 注册所有端点路由
api_router.include_router(auth.router, prefix="/auth", tags=["认证"])
api_router.include_router(review_sessions.router, prefix="/review_sessions", tags=["审查会话"])
api_router.include_router(files.router, prefix="/files", tags=["文件管理"])
api_router.include_router(conversations.router, prefix="/conversations", tags=["AI对话"])
api_router.include_router(smart_analysis.router, prefix="/smart_analysis", tags=["智能分析"])
api_router.include_router(risks.router, prefix="/risks", tags=["风险管理"])
api_router.include_router(knowledge.router, prefix="/knowledge", tags=["知识库"])
api_router.include_router(audit_planner.router, prefix="/audit_planner", tags=["审查计划"])
api_router.include_router(report.router, prefix="/report", tags=["报告生成"])
api_router.include_router(langgraph_audit.router, prefix="/langgraph_audit", tags=["LangGraph审查工作流"])

__all__ = [
    "api_router",
    "auth",
    "review_sessions", 
    "files",
    "risks",
    "conversations",
    "knowledge",
    "audit_planner",
    "report",
    "langgraph_audit"
]