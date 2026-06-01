#!/usr/bin/env python3
#python D:\Users\13176\Desktop\SR_2.0\backend\run_server.py --no-reload --skip-mcp
"""
Windows 兼容的服务器启动脚本
在启动 FastAPI 应用之前设置正确的事件循环策略
"""

import asyncio
import sys
import os
import subprocess
import time
import signal
import requests
import argparse
from pathlib import Path
import logging

# 尝试导入 app 配置以获取统一的日志格式
try:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    import app.core.config
except ImportError:
    # 如果导入失败，使用基本配置
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

logger = logging.getLogger("RunServer")

if sys.platform == "win32":
    if not isinstance(asyncio.get_event_loop_policy(), asyncio.WindowsSelectorEventLoopPolicy):
        try:
            # 强制设置事件循环策略
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
            logger.info("已设置Windows兼容的事件循环策略 (WindowsSelectorEventLoopPolicy)")
        except Exception as e:
            logger.warning(f"设置事件循环策略失败: {str(e)}")

import uvicorn

def check_mcp_server_running(host="127.0.0.1", port=18080, timeout=3):
    """检查MCP服务器是否正在运行"""
    try:
        response = requests.get(f"http://{host}:{port}/sse", timeout=timeout, stream=True)
        # 只要能连接上，且状态码是 200，就认为服务正常
        if response.status_code == 200:
            response.close()
            return True
        return False
    except (requests.exceptions.RequestException, Exception) as e:
        # print(f"检查MCP服务器失败: {e}")
        return False

def start_mcp_server():
    """启动MCP服务器"""
    logger.info("正在启动MCP服务器...")
    
    # 获取MCP服务器脚本路径
    backend_dir = Path(__file__).parent
    mcp_server_script = backend_dir / "app" / "mcp_server" / "server_sse.py"
    
    if not mcp_server_script.exists():
        logger.error(f"MCP服务器脚本不存在: {mcp_server_script}")
        return None
    
    try:
        # 在Windows上启动MCP服务器进程
        if sys.platform == "win32":
            # 使用 CREATE_NEW_PROCESS_GROUP 创建独立进程
            process = subprocess.Popen(
                [sys.executable, str(mcp_server_script)],
                cwd=str(backend_dir),
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )
        
        logger.info(f"MCP服务器已启动，进程ID: {process.pid}")
        
        # 等待服务器启动
        logger.info("等待MCP服务器启动完成...")
        for i in range(10):  # 最多等待10秒
            if check_mcp_server_running():
                logger.info("MCP服务器启动成功!")
                return process
            
            # 检查进程是否还活着
            if process.poll() is not None:
                logger.error(f"MCP服务器进程已退出，返回码: {process.returncode}")
                return None
                
            time.sleep(1)
            logger.info(f"  等待中... ({i+1}/10)")
        
        logger.warning("MCP服务器可能启动失败，但继续启动主服务器")
        return process
        
    except Exception as e:
        logger.error(f"启动MCP服务器失败: {str(e)}")
        return None

def signal_handler(signum, frame):
    """信号处理器，用于优雅关闭"""
    logger.info("\n收到中断信号，正在关闭服务器...")
    sys.exit(0)
    
if __name__ == "__main__":
    # 设置信号处理器
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 解析命令行参数
    parser = argparse.ArgumentParser(description="启动FastAPI服务器")
    parser.add_argument('--no-reload', action='store_true', help='禁用文件变动自动重载')
    parser.add_argument('--skip-mcp', action='store_true', help='跳过MCP服务器检查和启动')
    parser.add_argument('--host', default='0.0.0.0', help='绑定的主机地址')
    parser.add_argument('--port', type=int, default=9000, help='监听端口')
    args = parser.parse_args()
    
    # 确保我们在backend目录中
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(backend_dir)
    
    logger.info(f"当前工作目录: {os.getcwd()}")
    
    # 检查并启动MCP服务器
    mcp_process = None
    if not args.skip_mcp:
        logger.info("检查MCP服务器状态...")
        if check_mcp_server_running():
            logger.info("MCP服务器已在运行")
        else:
            logger.info("MCP服务器未运行，尝试启动...")
            mcp_process = start_mcp_server()
    else:
        logger.info("跳过MCP服务器检查")
    
    # 启动主服务器
    logger.info("启动 FastAPI 服务器...")
    
    try:
        # 配置uvicorn参数
        reload_enabled = not args.no_reload
        reload_message = "已禁用" if args.no_reload else "已启用"
        logger.info(f"文件变动自动重载: {reload_message}")
        
        uvicorn_config = {
            "app": "app.main:app",
            "host": args.host,
            "port": args.port,
            "reload": reload_enabled,
            "log_level": "info"
        }
        
        # 只有在启用reload时才设置reload_dirs
        if reload_enabled:
            uvicorn_config["reload_dirs"] = ["app"]
        
        uvicorn.run(**uvicorn_config)
        
    except KeyboardInterrupt:
        logger.info("\n收到键盘中断，正在关闭...")
    except Exception as e:
        logger.error(f"服务器启动失败: {str(e)}")
    finally:
        # 清理MCP进程
        if mcp_process and mcp_process.poll() is None:
            logger.info("正在关闭MCP服务器...")
            try:
                if sys.platform == "win32":
                    # Windows上发送CTRL_BREAK_EVENT信号
                    mcp_process.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    mcp_process.terminate()
                
                # 等待进程结束
                mcp_process.wait(timeout=5)
                logger.info("MCP服务器已关闭")
            except subprocess.TimeoutExpired:
                logger.warning("MCP服务器关闭超时，强制终止")
                mcp_process.kill()
            except Exception as e:
                logger.error(f"关闭MCP服务器时出错: {str(e)}")
        
        logger.info("所有服务已关闭")
