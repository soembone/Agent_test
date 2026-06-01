"""update_existing_status_values_to_chinese

Revision ID: 21bf26c801ae
Revises: 142f701c767d
Create Date: 2025-06-04 22:53:43.371024

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text


# revision identifiers, used by Alembic.
revision: str = '21bf26c801ae'
down_revision: Union[str, None] = '142f701c767d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """将现有的英文状态值转换为中文状态值"""
    connection = op.get_bind()
    
    try:
        # 检查当前数据中的状态值分布
        result = connection.execute(text("""
            SELECT status, COUNT(*) as count 
            FROM risk_items 
            WHERE status IS NOT NULL 
            GROUP BY status
        """))
        status_counts = dict(result.fetchall())
        print(f"当前状态值分布: {status_counts}")
        
        # 英文到中文的映射
        status_mapping = {
            'PENDING': '未处置',
            'MANUSCRIPT': '形成底稿', 
            'VERIFIED': '人工核实',
            'REJECTED': '忽略',
            'ACCEPTED': '移交线索'
        }
        
        # 逐个更新状态值
        for old_status, new_status in status_mapping.items():
            if old_status in status_counts:
                try:
                    result = connection.execute(text(f"""
                        UPDATE risk_items 
                        SET status = :new_status 
                        WHERE status = :old_status
                    """), {"new_status": new_status, "old_status": old_status})
                    
                    updated_count = result.rowcount
                    if updated_count > 0:
                        print(f"成功更新 {updated_count} 条记录: {old_status} -> {new_status}")
                    else:
                        print(f"没有找到状态为 {old_status} 的记录")
                        
                except Exception as e:
                    print(f"更新状态值 {old_status} -> {new_status} 时出错: {e}")
                    raise
        
        # 验证更新结果
        result = connection.execute(text("""
            SELECT status, COUNT(*) as count 
            FROM risk_items 
            WHERE status IS NOT NULL 
            GROUP BY status
        """))
        updated_status_counts = dict(result.fetchall())
        print(f"更新后的状态值分布: {updated_status_counts}")
        
        # 检查是否还有英文状态值
        english_statuses = [status for status in updated_status_counts.keys() 
                          if status in ['PENDING', 'MANUSCRIPT', 'VERIFIED', 'REJECTED', 'ACCEPTED']]
        if english_statuses:
            print(f"警告: 仍有英文状态值存在: {english_statuses}")
        else:
            print("所有状态值已成功转换为中文")
            
    except Exception as e:
        print(f"更新状态值时发生错误: {e}")
        raise


def downgrade() -> None:
    """将中文状态值转换回英文状态值"""
    connection = op.get_bind()
    
    try:
        # 中文到英文的映射
        status_mapping = {
            '未处置': 'PENDING',
            '形成底稿': 'MANUSCRIPT',
            '人工核实': 'VERIFIED', 
            '忽略': 'REJECTED',
            '移交线索': 'ACCEPTED'
        }
        
        # 检查当前数据中的状态值
        result = connection.execute(text("""
            SELECT status, COUNT(*) as count 
            FROM risk_items 
            WHERE status IS NOT NULL 
            GROUP BY status
        """))
        status_counts = dict(result.fetchall())
        print(f"回滚前状态值分布: {status_counts}")
        
        # 逐个回滚状态值
        for chinese_status, english_status in status_mapping.items():
            if chinese_status in status_counts:
                try:
                    result = connection.execute(text(f"""
                        UPDATE risk_items 
                        SET status = :english_status 
                        WHERE status = :chinese_status
                    """), {"english_status": english_status, "chinese_status": chinese_status})
                    
                    updated_count = result.rowcount
                    if updated_count > 0:
                        print(f"成功回滚 {updated_count} 条记录: {chinese_status} -> {english_status}")
                    else:
                        print(f"没有找到状态为 {chinese_status} 的记录")
                        
                except Exception as e:
                    print(f"回滚状态值 {chinese_status} -> {english_status} 时出错: {e}")
                    raise
        
        # 验证回滚结果
        result = connection.execute(text("""
            SELECT status, COUNT(*) as count 
            FROM risk_items 
            WHERE status IS NOT NULL 
            GROUP BY status
        """))
        rollback_status_counts = dict(result.fetchall())
        print(f"回滚后的状态值分布: {rollback_status_counts}")
        
    except Exception as e:
        print(f"回滚状态值时发生错误: {e}")
        raise