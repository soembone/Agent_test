"""
LangGraph 检查点管理器 - 基于 PostgreSQL 的持久化存储
"""

import asyncio
import uuid
from typing import Dict, Any, Optional, List, Tuple

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import StateGraph
from psycopg import AsyncConnection
from psycopg.rows import dict_row

from app.core.config import settings, get_logger
from app.schemas.sch_langgraph_audit import AuditWorkflowState

logger = get_logger(__name__)

class AsyncCheckpointManager:
    """LangGraph 异步检查点管理器"""
    
    def __init__(self):
        self._initialized = False
        self.postgres_saver: AsyncPostgresSaver = None
        self._conn: AsyncConnection = None

    async def initialize(self):
        """初始化检查点管理器"""
        if self._initialized:
            return
            
        try:
            logger.info("正在初始化 LangGraph 检查点管理器...")
            
            # 创建数据库连接
            self._conn = await AsyncConnection.connect(
                settings.LANGGRAPH_CHECKPOINT_URL,
                autocommit=True,
                prepare_threshold=0,
                row_factory=dict_row
            )
            
            # 创建 AsyncPostgresSaver 实例
            self.postgres_saver = AsyncPostgresSaver(self._conn)
            await self.postgres_saver.setup()

            self._initialized = True
            logger.info("LangGraph 异步检查点管理器初始化成功")
            
        except Exception as e:
            logger.error(f"初始化检查点管理器失败: {str(e)}")
            raise
    
    async def close(self):
        """关闭连接"""
        if self._conn:
            await self._conn.close()
            self._conn = None
        self.postgres_saver = None
        self._initialized = False
        logger.info("检查点管理器已关闭")
    
    def get_saver(self):
        """获取 AsyncPostgresSaver 实例"""
        if not self._initialized:
            raise RuntimeError("检查点管理器未初始化")
        return self.postgres_saver

    def generate_thread_id(self, review_session_id: int, workflow_type: str = "audit") -> str:
        """生成线程ID，用于标识特定的工作流执行"""
        return f"{workflow_type}_{review_session_id}_{uuid.uuid4().hex[:8]}"
    
    def generate_config_for_thread(self, thread_id: str) -> Dict[str, Any]:
        """为指定线程生成配置"""
        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": "",
                "checkpoint_id": None,
            }
        }
    
    async def get_latest_checkpoint(self, thread_id: str) -> Optional[Tuple[AuditWorkflowState, Dict[str, Any]]]:
        """获取最新的检查点"""
        if not self._initialized:
            await self.initialize()

        try:
            config = self.generate_config_for_thread(thread_id)
            
            # 使用AsyncPostgresSaver的aget_tuple方法
            saver = self.get_saver()
            checkpoint_tuple = await saver.aget_tuple(config)
            
            if not checkpoint_tuple:
                logger.warning(f"未找到检查点: {thread_id}")
                return None
            
            # 从检查点恢复状态
            checkpoint_data = checkpoint_tuple.checkpoint
            if not checkpoint_data:
                logger.warning(f"检查点数据为空: {thread_id}")
                return None
                
            channel_values = checkpoint_data.get("channel_values", {})
            
            try:
                # 创建审查工作流状态对象
                state = AuditWorkflowState(**channel_values)
                return state, checkpoint_tuple.metadata
                
            except Exception as validation_error:
                logger.error(f"创建状态对象失败: {str(validation_error)}")
                logger.error(f"原始数据: {channel_values}")
                return None
            
        except Exception as e:
            logger.error(f"获取检查点失败: {str(e)}")
            return None
    
    async def list_workflow_checkpoints(self, 
        thread_id: str, 
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """列出工作流的检查点历史"""
        if not self._initialized:
            await self.initialize()
            
        try:
            config = self.generate_config_for_thread(thread_id)
            
            # 获取检查点列表
            saver = self.get_saver()
            checkpoints = []
            async for checkpoint_tuple in saver.alist(config, limit=limit):
                checkpoints.append(checkpoint_tuple)
            
            result = []
            for checkpoint_tuple in checkpoints:
                result.append({
                    "config": checkpoint_tuple.config,
                    "checkpoint": checkpoint_tuple.checkpoint,
                    "metadata": checkpoint_tuple.metadata,
                    "created_at": checkpoint_tuple.checkpoint.get("ts") if checkpoint_tuple.checkpoint else None
                })
            
            logger.info(f"已获取检查点列表: {thread_id}, 数量: {len(result)}")
            return result
            
        except Exception as e:
            logger.error(f"列出工作流检查点失败: {str(e)}")
            return []
    
    async def delete_workflow_checkpoints(self, thread_id: str) -> bool:
        """删除工作流的所有检查点"""
        if not self._initialized:
            await self.initialize()
            
        try:
            # 使用 AsyncPostgresSaver 的 adelete_thread 方法
            saver = self.get_saver()
            await saver.adelete_thread(thread_id)
            
            logger.info(f"工作流检查点已删除: {thread_id}")
            return True
            
        except Exception as e:
            logger.error(f"删除工作流检查点失败: {str(e)}")
            return False
    
    def create_resumable_thread_id(self, review_session_id: int, workflow_type: str = "audit") -> str:
        """创建可恢复的线程ID - 基于会话ID的固定格式"""
        return f"{workflow_type}_{review_session_id}"

# 全局检查点管理器实例
checkpoint_manager = AsyncCheckpointManager()

async def initialize_checkpoint_manager():
    """初始化全局检查点管理器"""
    await checkpoint_manager.initialize()

async def cleanup_checkpoint_manager():
    """清理全局检查点管理器"""
    await checkpoint_manager.close()

# 便捷函数
async def get_latest_checkpoint(thread_id: str) -> Optional[Tuple[AuditWorkflowState, Dict[str, Any]]]:
    """获取最新检查点的便捷函数"""
    return await checkpoint_manager.get_latest_checkpoint(thread_id)

def create_resumable_thread_id(review_session_id: int, workflow_type: str = "audit") -> str:
    """创建可恢复的线程ID"""
    return checkpoint_manager.create_resumable_thread_id(review_session_id, workflow_type)
