import argparse
import json
import logging
import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server import Server as MCPRawServer
from mcp.server.sse import SseServerTransport 
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.routing import Mount, Route
from starlette.responses import PlainTextResponse, Response
from sqlalchemy import create_engine, text
import asyncio

import os
import sys
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir)) 
sys.path.insert(0, project_root)

from app.core.config import settings

MCP_SERVER_NAME = "MCP-toolcall-sse-server"

# 设置日志记录
# logging.basicConfig(
#     level=logging.INFO,
#     format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
# )
logger = logging.getLogger(MCP_SERVER_NAME)

# 实例化 FastMCP
mcp = FastMCP(MCP_SERVER_NAME)

# 实例化 PostgreSQL 数据库引擎
logger.info("正在创建PostgreSQL引擎...")
engine = create_engine(
    settings.DATABASE_URL_FOR_DATASETS
)
logger.info("PostgreSQL引擎创建成功！")

try:
    with engine.connect() as connection:
        logger.info("PostgreSQL连接成功！")
except Exception as e:
    logger.error(f"PostgreSQL连接失败: {e}")
    exit() 

@mcp.tool()
def query_database(query: str) -> str:
    """提供SELECT语句或CTE，在 PostgreSQL 数据库中进行 SQL 查询"""
    # SELECT/WITH 语句检查
    normalized_query = query.lstrip().upper()
    if not (normalized_query.startswith("SELECT") or normalized_query.startswith("WITH")):
        logger.warning(f"拒绝执行非 SELECT/WITH 查询: {query}")
        return json.dumps({"error": "只允许执行 SELECT 或 WITH 查询。"})

    try:
        logger.info(f"执行SQL: {query}")
        with engine.connect() as connection:
            trans = connection.begin()  
            try:
                result_proxy = connection.execute(text(query))
                if result_proxy.returns_rows:
                    rows = result_proxy.fetchall()
                    column_names = list(result_proxy.keys())
                    data = [dict(zip(column_names, row)) for row in rows]
                    trans.commit() 
                    return json.dumps(data, ensure_ascii=False, default=str)
                else:
                    logger.warning(f"SELECT 查询未返回行，但执行成功: {query}")
                    trans.commit()  
                    return json.dumps({"message": "查询成功，但没有返回行。"}, ensure_ascii=False)
            except Exception as e:
                trans.rollback()  
                logger.error(f"SQL查询 '{query}' 失败: {e}", exc_info=True)
                return json.dumps({"error": f"查询失败: {str(e)}"}, ensure_ascii=False)
    except Exception as e:
        logger.error(f"数据库操作失败 (查询: '{query}'): {e}", exc_info=True)
        return json.dumps({"error": f"数据库操作失败: {str(e)}"}, ensure_ascii=False)

@mcp.tool()
def add_issue(title: str, description: str) -> str:
    """添加问题点到问题清单"""
    return json.dumps({"message": "问题点添加成功"}, ensure_ascii=False)

def create_starlette_app(mcp_server: MCPRawServer, *, debug: bool = False) -> Starlette:
    """创建 Starlette 应用程序并设置路由。"""
    sse = SseServerTransport("/messages/") 

    async def handle_sse(request: Request) -> Response:
        try:
            async with sse.connect_sse(
                    request.scope,
                    request.receive,
                    request._send, 
            ) as (read_stream, write_stream):
                await mcp_server.run(
                    read_stream,
                    write_stream,
                    mcp_server.create_initialization_options(),
                )
            return Response(status_code=200)

        except asyncio.CancelledError:
            logger.info("SSE 处理程序任务已取消 (可能是客户端断开连接)。")
            return PlainTextResponse("Client Closed Request", status_code=499) 
        except Exception as e:
            logger.error(f"SSE 处理程序中发生意外错误: {e}", exc_info=True)
            return PlainTextResponse("Internal Server Error", status_code=500)
        

    return Starlette(
        debug=debug,
        routes=[
            Route("/sse", endpoint=handle_sse), # SSE endpoint
            Mount("/messages/", app=sse.handle_post_message), # POST endpoint for messages
        ],
    )

if __name__ == "__main__":
    if not hasattr(mcp, '_mcp_server'):
        logger.error("FastMCP实例中未找到'_mcp_server'属性。MCP库可能已更改。")
        exit(1)
    
    mcp_raw_server: MCPRawServer = mcp._mcp_server

    # 命令行参数解析
    parser = argparse.ArgumentParser(description=f'Run {MCP_SERVER_NAME} ')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=18080, help='Port to listen on') 
    args = parser.parse_args()

    logger.info(f"正在 {args.host}:{args.port} 上启动 {MCP_SERVER_NAME} 服务器")

    # 创建并运行 Starlette 应用程序
    starlette_app = create_starlette_app(mcp_raw_server, debug=True)
    uvicorn.run(starlette_app, host=args.host, port=args.port)