"""
测试脚本：专门测试工作流的创建、运行和检查点恢复功能
使用 review_session_id=99 的审查会话数据
"""
import json
import asyncio
import time
import sys
import os
from typing import List, Dict, Any, Optional

# 在Windows上设置兼容的事件循环策略
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# 添加项目路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(current_dir))))
backend_root = os.path.join(project_root, 'backend')
sys.path.insert(0, backend_root)

from app.db.models.review_session import ReviewSession
from app.ai_components.langgraph_audit.audit_workflow import get_audit_workflow, cleanup_audit_workflow, AuditWorkflow
from app.ai_components.langgraph_audit.checkpoint_manager import checkpoint_manager, create_resumable_thread_id
from app.schemas.sch_langgraph_audit import AuditWorkflowState
from app.ai_components.langgraph_audit.stream_events import StreamEvent, StreamEventType
from app.core.config import get_logger

# 导入数据库相关模块
from app.db.db_session import get_db_context
from app.db.crud.crud_review_session import review_session_manager

logger = get_logger(__name__)


class WorkflowTestRunner:
    """工作流测试运行器"""
    def __init__(self, review_session_id: int = 99):
        self.review_session_id = review_session_id
        self.workflow: Optional[AuditWorkflow] = None
        self.thread_id: Optional[str] = None
        self.test_data: Dict[str, Any] = {}
    
    async def setup_test_data(self) -> bool:
        """设置测试数据"""
        try:
            print(f"🔍 正在获取审查会话数据 (ID: {self.review_session_id})")
            
            with get_db_context() as db:
                review_session = review_session_manager.get(db, id=self.review_session_id)
                if not review_session:
                    print(f"❌ 审查会话ID={self.review_session_id}不存在")
                    return False
                
                # 提取测试数据
                self.test_data = {
                    'topic': review_session.review_topic or review_session.name or "数据审查测试",
                    'regulations_summary': review_session.regulations_summary_for_prompt or "",
                    'schema_info': review_session.datasets_schema_for_prompt or "",
                    'additional_context': review_session.supplementary_infos or "",
                    'user_requirements': self._extract_user_requirements(review_session.setting_json)
                }
                
                # 验证必要数据
                if not self.test_data['regulations_summary'] and not self.test_data['schema_info']:
                    print("⚠️ 警告：审查会话缺少规章制度摘要和数据集结构信息")
                
                print(f"✅ 测试数据准备完成:")
                print(f"   主题: {self.test_data['topic']}")
                print(f"   规章制度摘要: {'已设置' if self.test_data['regulations_summary'] else '未设置'}")
                print(f"   数据结构信息: {'已设置' if self.test_data['schema_info'] else '未设置'}")
                print(f"   用户需求: {self.test_data['user_requirements'][:50]}..." if self.test_data['user_requirements'] else "   用户需求: 未设置")
                
                return True
                
        except Exception as e:
            logger.error(f"设置测试数据失败: {str(e)}")
            print(f"❌ 设置测试数据失败: {str(e)}")
            return False
    
    def _extract_user_requirements(self, setting_json: Optional[Dict[str, Any]]) -> str:
        """提取用户需求"""
        if not setting_json:
            return ""
        
        requirements_parts = []
        if setting_json.get('project_name'):
            requirements_parts.append(f"项目名称: {setting_json['project_name']}")
        if setting_json.get('goods'):
            goods_list = []
            for good in setting_json['goods']:
                goods_name = good.get('name', '')
                goods_category = good.get('category', '')
                goods_list.append(f"{goods_name}(大类:{goods_category})")
            if goods_list:
                requirements_parts.append(f"关注物资类型: {', '.join(goods_list)}")
        if setting_json.get('condition'):
            requirements_parts.append(f"重点关注条件: {'; '.join(setting_json['condition'])}")
        
        return "; ".join(requirements_parts)
    
    async def create_workflow(self) -> bool:
        """创建工作流实例"""
        try:
            print("🏗️ 正在创建工作流实例...")
            self.workflow = await get_audit_workflow(self.review_session_id)
            self.thread_id = create_resumable_thread_id(self.review_session_id)
            
            print(f"✅ 工作流创建成功")
            print(f"   线程ID: {self.thread_id}")
            print(f"   检查点管理器状态: {'已初始化' if checkpoint_manager._initialized else '未初始化'}")
            
            return True
            
        except Exception as e:
            logger.error(f"创建工作流失败: {str(e)}")
            print(f"❌ 创建工作流失败: {str(e)}")
            return False
    
    async def run_workflow_partially(self, stop_after_steps: int = 2) -> bool:
        """运行工作流的部分步骤"""
        try:
            print(f"🚀 开始运行工作流 (限制执行 {stop_after_steps} 个步骤)")
            
            if not self.workflow:
                print("❌ 工作流未创建")
                return False
            
            step_count = 0
            event_count = 0
            
            # 使用生成器运行工作流
            async for event in self.workflow.run_workflow(
                topic=self.test_data['topic'],
                regulations_summary=self.test_data['regulations_summary'],
                user_requirements=self.test_data['user_requirements'],
                schema_info=self.test_data['schema_info'],
                additional_context=self.test_data['additional_context'],
                resume_from_checkpoint=False
            ):
                event_count += 1
                
                # 显示事件信息
                if event.event_type == StreamEventType.STEP_START:
                    step_count += 1
                    print(f"📋 步骤 {step_count}: {event.data.get('step_name', '未知步骤')}")
                    print(f"   描述: {event.data.get('description', '无描述')}")
                    
                    # 如果达到指定步骤数，停止执行
                    if step_count >= stop_after_steps:
                        print(f"⏹️ 已执行 {step_count} 个步骤，停止执行以便测试检查点恢复")
                        break
                
                elif event.event_type == StreamEventType.STEP_COMPLETE:
                    print(f"✅ 步骤完成: {event.data.get('step_name', '未知步骤')}")
                    summary = event.data.get('summary', '')
                    if summary:
                        print(f"   摘要: {summary}")
                
                elif event.event_type == StreamEventType.ERROR:
                    print(f"❌ 错误: {event.data.get('error', '未知错误')}")
                    return False
                
                elif event.event_type == StreamEventType.WORKFLOW_COMPLETE:
                    print(f"🎉 工作流完成: {event.data.get('summary', '无摘要')}")
                    break
                
                # 限制输出数量
                if event_count > 20:
                    print("... (限制输出，更多事件省略)")
                    break
            
            print(f"✅ 工作流部分运行完成 (执行了 {step_count} 个步骤)")
            return True
            
        except Exception as e:
            logger.error(f"运行工作流失败: {str(e)}")
            print(f"❌ 运行工作流失败: {str(e)}")
            return False
    
    async def list_checkpoints(self) -> List[Dict[str, Any]]:
        """列出工作流检查点"""
        try:
            print("📋 正在列出工作流检查点...")
            
            if not self.thread_id:
                print("❌ 线程ID未设置")
                return []
            
            checkpoints = await checkpoint_manager.list_workflow_checkpoints(self.thread_id)
            
            if not checkpoints:
                print("📭 没有找到检查点")
                return []
            
            print(f"📦 找到 {len(checkpoints)} 个检查点:")
            for i, checkpoint in enumerate(checkpoints, 1):
                metadata = checkpoint.get('metadata', {})
                config = checkpoint.get('config', {})
                created_at = checkpoint.get('created_at', '未知')
                
                print(f"   {i}. 步骤: {metadata.get('step', '未知')}")
                print(f"      时间: {created_at}")
                print(f"      线程ID: {config.get('configurable', {}).get('thread_id', '未知')}")
                if metadata.get('review_session_id'):
                    print(f"      会话ID: {metadata['review_session_id']}")
                    
                # 添加检查点标识符用于后续恢复
                checkpoint['checkpoint_id'] = f"checkpoint_{i}"
            
            return checkpoints
            
        except Exception as e:
            logger.error(f"列出检查点失败: {str(e)}")
            print(f"❌ 列出检查点失败: {str(e)}")
            return []
    
    async def resume_from_checkpoint(self, checkpoint_id: Optional[str] = None) -> bool:
        """从检查点恢复工作流"""
        try:
            print(f"🔄 正在从检查点恢复工作流...")
            
            if not self.workflow:
                print("❌ 工作流未创建")
                return False
            
            # 获取最新检查点
            if not checkpoint_id:
                checkpoints = await self.list_checkpoints()
                if not checkpoints:
                    print("❌ 没有可用的检查点")
                    return False
                
                # 使用最新的检查点
                checkpoint_id = checkpoints[0].get('checkpoint_id')
                print(f"🎯 使用最新检查点: {checkpoint_id}")
            
            event_count = 0
            step_count = 0
            
            # 从检查点恢复并继续执行
            async for event in self.workflow.run_workflow(
                topic=self.test_data['topic'],
                regulations_summary=self.test_data['regulations_summary'],
                user_requirements=self.test_data['user_requirements'],
                schema_info=self.test_data['schema_info'],
                additional_context=self.test_data['additional_context'],
                resume_from_checkpoint=True,
                checkpoint_id=checkpoint_id
            ):
                event_count += 1
                
                # 显示事件信息
                if event.event_type == StreamEventType.STEP_START:
                    step_count += 1
                    print(f"🔄 恢复步骤 {step_count}: {event.data.get('step_name', '未知步骤')}")
                    
                elif event.event_type == StreamEventType.STEP_COMPLETE:
                    print(f"✅ 恢复步骤完成: {event.data.get('step_name', '未知步骤')}")
                    
                elif event.event_type == StreamEventType.ERROR:
                    print(f"❌ 恢复过程中出错: {event.data.get('error', '未知错误')}")
                    return False
                    
                elif event.event_type == StreamEventType.WORKFLOW_COMPLETE:
                    print(f"🎉 从检查点恢复的工作流完成: {event.data.get('summary', '无摘要')}")
                    break
                
                # 限制输出数量
                if event_count > 15:
                    print("... (限制输出，更多事件省略)")
                    break
            
            print(f"✅ 从检查点恢复执行完成 (执行了 {step_count} 个步骤)")
            return True
            
        except Exception as e:
            logger.error(f"从检查点恢复失败: {str(e)}")
            print(f"❌ 从检查点恢复失败: {str(e)}")
            return False
    
    async def cleanup(self) -> bool:
        """清理测试数据"""
        try:
            print("🧹 正在清理测试数据...")
            
            if self.thread_id:
                deleted = await checkpoint_manager.delete_workflow_checkpoints(self.thread_id)
                if deleted:
                    print(f"✅ 已删除线程 {self.thread_id} 的检查点")
                else:
                    print(f"⚠️ 未找到线程 {self.thread_id} 的检查点，可能已被删除")
            
            return True
            
        except Exception as e:
            logger.error(f"清理测试数据失败: {str(e)}")
            print(f"❌ 清理测试数据失败: {str(e)}")
            return False


async def run_workflow_checkpoint_test():
    """运行工作流检查点测试"""
    print("🧪 工作流检查点功能测试")
    print("=" * 60)
    
    # 创建测试运行器
    test_runner = WorkflowTestRunner(review_session_id=99)
    
    try:
        # 1. 设置测试数据
        print("\n🔧 第1步：设置测试数据")
        if not await test_runner.setup_test_data():
            print("❌ 测试数据设置失败，退出测试")
            return
        
        # 2. 创建工作流
        print("\n🏗️ 第2步：创建工作流")
        if not await test_runner.create_workflow():
            print("❌ 工作流创建失败，退出测试")
            return
        
        # 3. 运行工作流的部分步骤
        print("\n🚀 第3步：运行工作流的部分步骤")
        if not await test_runner.run_workflow_partially(stop_after_steps=2):
            print("❌ 工作流部分运行失败，退出测试")
            return
        
        # 4. 列出检查点
        print("\n📋 第4步：列出检查点")
        checkpoints = await test_runner.list_checkpoints()
        if not checkpoints:
            print("❌ 没有找到检查点，退出测试")
            return
        
        # 5. 询问是否继续从检查点恢复
        print("\n🔄 第5步：从检查点恢复执行")
        choice = input("是否从检查点恢复并继续执行工作流？(y/n): ").strip().lower()
        
        if choice == 'y':
            if not await test_runner.resume_from_checkpoint():
                print("❌ 从检查点恢复失败")
                return
        else:
            print("⏭️ 跳过检查点恢复测试")
        
        # 6. 显示最终状态
        print("\n📊 第6步：显示最终状态")
        final_checkpoints = await test_runner.list_checkpoints()
        print(f"最终检查点数量: {len(final_checkpoints)}")
        
        # 7. 询问是否清理测试数据
        print("\n🧹 第7步：清理测试数据")
        cleanup_choice = input("是否清理测试产生的检查点数据？(y/n): ").strip().lower()
        
        if cleanup_choice == 'y':
            await test_runner.cleanup()
        else:
            print("⏭️ 保留测试数据")
        
        print("\n🎉 工作流检查点测试完成!")
        
    except KeyboardInterrupt:
        print("\n⏹️ 用户中断测试")
    except Exception as e:
        logger.error(f"测试过程中发生错误: {str(e)}")
        print(f"❌ 测试过程中发生错误: {str(e)}")
    finally:
        # 确保清理资源
        if hasattr(test_runner, 'workflow') and test_runner.workflow:
            print("🔧 正在清理工作流资源...")


async def interactive_test():
    """交互式测试"""
    print("🎮 交互式工作流检查点测试")
    print("=" * 60)
    
    test_runner = WorkflowTestRunner(review_session_id=99)
    
    # 设置测试数据
    if not await test_runner.setup_test_data():
        return
    
    # 创建工作流
    if not await test_runner.create_workflow():
        return
    
    while True:
        print("\n📋 请选择测试操作:")
        print("1. 运行工作流(部分步骤)")
        print("2. 列出检查点")
        print("3. 从检查点恢复")
        print("4. 清理检查点数据")
        print("5. 退出测试")
        
        choice = input("请输入选择 (1-5): ").strip()
        
        if choice == "1":
            await test_runner.run_workflow_partially(stop_after_steps=2)
        elif choice == "2":
            await test_runner.list_checkpoints()
        elif choice == "3":
            await test_runner.resume_from_checkpoint()
        elif choice == "4":
            await test_runner.cleanup()
        elif choice == "5":
            print("👋 退出测试")
            break
        else:
            print("❌ 无效选择，请重试")


def main():
    """主函数"""
    print("🧪 工作流检查点功能测试脚本")
    print("=" * 60)
    
    # 选择测试模式
    mode = input("请选择测试模式：\n1. 自动测试\n2. 交互式测试\n请输入选择(1或2): ").strip()
    
    if mode == "1":
        asyncio.run(run_workflow_checkpoint_test())
    elif mode == "2":
        asyncio.run(interactive_test())
    else:
        print("❌ 无效选择，退出程序")


if __name__ == "__main__":
    main()
