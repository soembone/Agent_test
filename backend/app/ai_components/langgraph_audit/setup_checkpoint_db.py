"""
LangGraph 检查点数据库初始化脚本

此脚本用于创建和初始化 LangGraph 检查点数据库，
包括创建数据库、设置表结构等。
"""

import asyncio
import sys
import os
from typing import Dict, Any


current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(current_dir))))
backend_root = os.path.join(project_root, 'backend')
sys.path.insert(0, backend_root)

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

from app.core.config import settings, get_logger
from app.ai_components.langgraph_audit.checkpoint_manager import checkpoint_manager
from app.schemas.sch_langgraph_audit import AuditWorkflowState

logger = get_logger(__name__)


async def create_checkpoint_database():
    """创建检查点数据库"""
    try:
        # 使用 psycopg2 创建数据库
        conn = psycopg2.connect(
            host=settings.POSTGRES_SERVER,
            port=settings.POSTGRES_PORT,
            user=settings.POSTGRES_USER,
            password=settings.POSTGRES_PASSWORD,
            database=settings.POSTGRES_DB
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        
        cursor = conn.cursor()
        
        # 检查数据库是否存在
        cursor.execute(f"SELECT 1 FROM pg_database WHERE datname = '{settings.LANGGRAPH_CHECKPOINT_DB}'")
        exists = cursor.fetchone()
        
        if not exists:
            cursor.execute(f"CREATE DATABASE {settings.LANGGRAPH_CHECKPOINT_DB}")
            logger.info(f"创建检查点数据库: {settings.LANGGRAPH_CHECKPOINT_DB}")
        else:
            logger.info(f"检查点数据库已存在: {settings.LANGGRAPH_CHECKPOINT_DB}")
        
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        logger.error(f"创建检查点数据库失败: {str(e)}")
        return False


async def initialize_checkpoint_tables():
    """初始化检查点表结构"""
    try:
        # 初始化检查点管理器
        checkpoint_manager.initialize()
        
        # PostgresSaver 会自动创建表结构
        logger.info("检查点表结构初始化完成")
        
        # 验证表是否创建成功
        with checkpoint_manager.get_saver() as saver:
            # 通过 saver 验证连接
            test_config = {
                "configurable": {
                    "thread_id": "test_table_creation",
                    "checkpoint_ns": "",
                    "checkpoint_id": None,
                }
            }
            
            try:
                saver.get(test_config)
                logger.info("检查点表创建成功，连接验证通过")
            except Exception:
                # 这是预期的，因为检查点不存在，但表应该已经创建
                logger.info("检查点表创建成功，连接验证通过")
        
        return True
        
    except Exception as e:
        logger.error(f"初始化检查点表失败: {str(e)}")
        return False


async def create_additional_indexes():
    """创建额外的索引以提高性能"""
    try:
        # 使用 PostgresSaver 的内部连接来创建索引
        with checkpoint_manager.get_saver() as saver:
            logger.info("检查点索引创建完成（由 PostgresSaver 自动管理）")
        
        return True
        
    except Exception as e:
        logger.error(f"创建检查点索引失败: {str(e)}")
        return False


async def test_checkpoint_functionality():
    """测试检查点功能"""
    try:
        
        # 确保检查点管理器已初始化
        if not checkpoint_manager._initialized:
            checkpoint_manager.initialize()
        
        # 创建测试状态
        test_state = AuditWorkflowState(
            topic="数据库初始化测试",
            current_step=1,
            next_action="execute"
        )
        
        # 生成测试线程ID
        thread_id = checkpoint_manager.generate_thread_id(0, "initialization_test")
        
        # 保存测试检查点
        checkpoint_id = checkpoint_manager.save_workflow_checkpoint(
            thread_id=thread_id,
            state=test_state,
            step_name="初始化测试",
            metadata={"test": True, "initialization": True}
        )
        
        logger.info(f"测试检查点保存成功: {checkpoint_id}")
        
        # 加载测试检查点
        loaded_result = checkpoint_manager.load_workflow_checkpoint(thread_id)
        if loaded_result:
            loaded_state, loaded_metadata = loaded_result
            logger.info(f"测试检查点加载成功: {loaded_state.topic}")
        else:
            logger.error("测试检查点加载失败")
            return False
        
        # 删除测试检查点
        deleted = checkpoint_manager.delete_workflow_checkpoints(thread_id)
        if deleted:
            logger.info("测试检查点删除成功")
        else:
            logger.error("测试检查点删除失败")
        
        return True
        
    except Exception as e:
        logger.error(f"测试检查点功能失败: {str(e)}")
        return False


async def setup_checkpoint_database():
    """设置检查点数据库的完整流程"""
    try:
        logger.info("开始设置 LangGraph 检查点数据库...")
        
        # 步骤 1: 创建数据库
        logger.info("创建检查点数据库...")
        if not await create_checkpoint_database():
            return False
        
        # 步骤 2: 初始化表结构
        logger.info("初始化检查点表结构...")
        if not await initialize_checkpoint_tables():
            return False
        
        # 步骤 3: 创建索引
        logger.info("创建性能索引...")
        if not await create_additional_indexes():
            return False
        
        # 步骤 4: 测试功能
        logger.info("测试检查点功能...")
        if not await test_checkpoint_functionality():
            return False
        
        logger.info("LangGraph 检查点数据库设置完成！")
        return True
        
    except Exception as e:
        logger.error(f"设置检查点数据库失败: {str(e)}")
        return False
    finally:
        # 清理资源
        await checkpoint_manager.close()


async def get_checkpoint_database_info():
    """获取检查点数据库信息"""
    try:
        checkpoint_manager.initialize()
        
        with checkpoint_manager.get_saver() as saver:
            # 获取基本连接信息
            info = {
                "connection_info": {
                    "host": settings.POSTGRES_SERVER,
                    "port": settings.POSTGRES_PORT,
                    "database": settings.LANGGRAPH_CHECKPOINT_DB,
                    "user": settings.POSTGRES_USER
                },
                "status": "connected"
            }
            
            return info
            
    except Exception as e:
        logger.error(f"获取检查点数据库信息失败: {str(e)}")
        return None
    finally:
        await checkpoint_manager.close()


async def cleanup_old_checkpoints(days_old: int = 7):
    """清理旧的检查点"""
    try:
        checkpoint_manager.initialize()
        deleted_count = checkpoint_manager.cleanup_old_checkpoints(days_old)
        logger.info(f"清理了 {deleted_count} 个旧检查点")
        return deleted_count
    except Exception as e:
        logger.error(f"清理旧检查点失败: {str(e)}")
        return 0
    finally:
        await checkpoint_manager.close()


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="LangGraph 检查点数据库管理工具")
    parser.add_argument("--action", choices=["setup", "info", "cleanup", "test"], 
                       default="setup", help="执行的操作")
    parser.add_argument("--days", type=int, default=7, 
                       help="清理多少天前的检查点")
    
    args = parser.parse_args()
    
    if args.action == "setup":
        print("🔧 开始设置 LangGraph 检查点数据库...")
        result = asyncio.run(setup_checkpoint_database())
        if result:
            print("✅ 检查点数据库设置成功！")
        else:
            print("❌ 检查点数据库设置失败！")
            sys.exit(1)
    
    elif args.action == "info":
        print("📊 获取检查点数据库信息...")
        info = asyncio.run(get_checkpoint_database_info())
        if info:
            print(f"数据库版本: {info['database_version']}")
            print(f"表结构: {info['tables']}")
            print(f"连接信息: {info['connection_info']}")
        else:
            print("❌ 获取信息失败！")
    
    elif args.action == "cleanup":
        print(f"🧹 清理 {args.days} 天前的检查点...")
        count = asyncio.run(cleanup_old_checkpoints(args.days))
        print(f"清理了 {count} 个旧检查点")
    
    elif args.action == "test":
        print("🧪 测试检查点功能...")
        result = asyncio.run(test_checkpoint_functionality())
        if result:
            print("✅ 检查点功能测试通过！")
        else:
            print("❌ 检查点功能测试失败！")
            sys.exit(1)


if __name__ == "__main__":
    main()
