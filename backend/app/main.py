import asyncio
from math import log
import sys
from pathlib import Path
from app.core.config import settings, get_logger

logger = get_logger(__name__)

if sys.platform == "win32":
    if not isinstance(asyncio.get_event_loop_policy(), asyncio.WindowsSelectorEventLoopPolicy):
        try:
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
            logger.info("已设置Windows兼容的事件循环策略")
        except Exception as e:
            logger.warning(f"设置事件循环策略失败: {str(e)}")

from fastapi import FastAPI
from contextlib import asynccontextmanager
from typing import Optional
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import api_router as api_router_v1
from app.services.mcp_client_service import MCPClientService
from app.ai_components.langgraph_audit.checkpoint_manager import initialize_checkpoint_manager, cleanup_checkpoint_manager
from app.ai_components.mcp_tool_manager import initialize_mcp_tool_manager, cleanup_mcp_tool_manager

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("应用启动: 正在初始化服务...")
    
    # 初始化 MCPClientService
    service_instance = MCPClientService()
    try:
        await service_instance.initialize()
        app.state.mcp_service = service_instance
        logger.info("MCPClientService 初始化成功并已存储在 app.state 中。")
        logger.info(f"使用的大模型: {service_instance.llm.model_name}")
    except Exception as e:
        logger.error(f"MCPClientService 在启动期间初始化失败: {e}", exc_info=True)
        app.state.mcp_service = None
    
    # 初始化检查点管理器
    try:
        await initialize_checkpoint_manager()
        logger.info("LangGraph 检查点管理器初始化成功。")
    except Exception as e:
        logger.error(f"LangGraph 检查点管理器初始化失败: {e}", exc_info=True)
    
    # 初始化MCP工具管理器
    try:
        await initialize_mcp_tool_manager()
        logger.info("MCP 工具管理器初始化成功。")
    except Exception as e:
        logger.error(f"MCP 工具管理器初始化失败: {e}", exc_info=True)
    
    yield # APP运行
    
    logger.info("应用关闭: 正在清理服务...")
    
    # 清理 MCPClientService
    if hasattr(app.state, 'mcp_service') and app.state.mcp_service and app.state.mcp_service._initialized:
        try:
            await app.state.mcp_service.acleanup()
            logger.info("MCPClientService 清理成功。")
        except Exception as e:
            logger.error(f"MCPClientService 清理期间出错: {e}", exc_info=True)
    app.state.mcp_service = None
    
    # 清理检查点管理器
    try:
        await cleanup_checkpoint_manager()
        logger.info("LangGraph 检查点管理器清理成功。")
    except Exception as e:
        logger.error(f"检查点管理器清理期间出错: {e}", exc_info=True)
    
    # 清理MCP工具管理器
    try:
        await cleanup_mcp_tool_manager()
        logger.info("MCP 工具管理器清理成功。")
    except Exception as e:
        logger.error(f"MCP 工具管理器清理期间出错: {e}", exc_info=True)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.PROJECT_VERSION,
    lifespan=lifespan,
)

# 添加 CORS 中间件
from fastapi.middleware.cors import CORSMiddleware
# origins = [
#     "http://localhost",
#     "http://192.168.8.64:52240", 
# ]

allowed_origin_pattern = r"http?://(127\.0\.0\.1|localhost|192\.168\.8\.64|sawfly-curious-treefrog.ngrok-free.app)(:[0-9]+)?"

app.add_middleware(
    CORSMiddleware,
    # allow_origins=origins,
    allow_origin_regex=allowed_origin_pattern, # 允许所有来源的请求
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router_v1, prefix="/api/v1") # 确保 API_V1_STR 与此处前缀一致或通过 settings 获取

@app.get("/")
async def root():
    return RedirectResponse(url="/views/index.html")


def mount_frontend(app: FastAPI) -> None:
    project_root = Path(__file__).resolve().parents[2]
    frontend_root = project_root / "frontend2.0"
    views_dir = frontend_root / "layuiAdmin" / "src" / "views"
    layuiadmin_dir = frontend_root / "layuiAdmin" / "src" / "layuiadmin"
    assets_dir = frontend_root / "assets"
    langgraph_audit_dir = frontend_root / "langgraph_audit"

    static_mappings = [
        ("/layuiadmin", layuiadmin_dir),
        ("/assets", assets_dir),
        ("/langgraph_audit", langgraph_audit_dir),
        ("/layuiAdmin/src/views", views_dir),
        ("/layuiAdmin/src/layuiadmin", layuiadmin_dir),
        ("/layuiAdmin/src/assets", assets_dir),
    ]

    for route_path, directory in static_mappings:
        if directory.exists():
            app.mount(route_path, StaticFiles(directory=directory), name=route_path.strip("/"))
        else:
            logger.warning("前端静态目录不存在: %s", directory)

    if views_dir.exists():
        app.mount("/views", StaticFiles(directory=views_dir, html=True), name="frontend-views")
        app.mount("/", StaticFiles(directory=views_dir, html=True), name="frontend")
    else:
        logger.warning("前端页面目录不存在: %s", views_dir)


mount_frontend(app)

# uvicorn app.main:app --port 9000  --host 0.0.0.0