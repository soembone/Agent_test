"""final_risk

Revision ID: 9fc50c97ac79
Revises: 21bf26c801ae
Create Date: 2025-06-04 22:57:26.903516

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '9fc50c97ac79'
down_revision: Union[str, None] = '21bf26c801ae'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """将所有中文枚举值转换为英文"""
    connection = op.get_bind()
    
    try:
        # 首先检查当前枚举类型和数据状态
        result = connection.execute(text("""
            SELECT enumlabel 
            FROM pg_enum e 
            JOIN pg_type t ON e.enumtypid = t.oid 
            WHERE t.typname = 'riskstatus'
            ORDER BY e.enumsortorder
        """))
        current_enum_values = [row[0] for row in result.fetchall()]
        print(f"当前枚举值: {current_enum_values}")
        
        # 检查实际数据中的状态值分布
        result = connection.execute(text("""
            SELECT status, COUNT(*) as count 
            FROM risk_items 
            WHERE status IS NOT NULL 
            GROUP BY status
        """))
        status_counts = dict(result.fetchall())
        print(f"当前数据中状态值分布: {status_counts}")
        
        # 创建新的英文枚举类型
        new_enum = postgresql.ENUM(
            'PENDING', 'MANUSCRIPT', 'VERIFIED', 'REJECTED', 'ACCEPTED',
            name='riskstatus_english'
        )
        new_enum.create(connection)
        print("创建了新的英文枚举类型: riskstatus_english")
        
        # 添加临时列
        op.add_column('risk_items', sa.Column('status_temp', new_enum, nullable=True))
        print("添加了临时列: status_temp")
        
        # 使用CASE语句进行批量转换
        conversion_sql = text("""
            UPDATE risk_items 
            SET status_temp = CASE 
                WHEN status = '未处置' THEN 'PENDING'::riskstatus_english
                WHEN status = '形成底稿' THEN 'MANUSCRIPT'::riskstatus_english
                WHEN status = '人工核实' THEN 'VERIFIED'::riskstatus_english
                WHEN status = '忽略' THEN 'REJECTED'::riskstatus_english
                WHEN status = '移交线索' THEN 'ACCEPTED'::riskstatus_english
                ELSE 'PENDING'::riskstatus_english
            END
            WHERE status IS NOT NULL
        """)
        
        result = connection.execute(conversion_sql)
        print(f"转换了 {result.rowcount} 条记录的状态值")
        
        # 处理NULL值
        result = connection.execute(text("""
            UPDATE risk_items 
            SET status_temp = 'PENDING'::riskstatus_english
            WHERE status IS NULL
        """))
        if result.rowcount > 0:
            print(f"设置了 {result.rowcount} 条NULL记录的默认值为 PENDING")
        
        # 删除原status列
        op.drop_column('risk_items', 'status')
        print("删除了原status列")
        
        # 重命名临时列为status
        op.alter_column('risk_items', 'status_temp', new_column_name='status')
        print("重命名临时列为status")
        
        # 删除旧的枚举类型
        connection.execute(text("DROP TYPE IF EXISTS riskstatus CASCADE"))
        print("删除了旧的枚举类型")
        
        # 重命名新枚举类型
        connection.execute(text("ALTER TYPE riskstatus_english RENAME TO riskstatus"))
        print("重命名新枚举类型为riskstatus")
        
        # 验证转换结果
        result = connection.execute(text("""
            SELECT status, COUNT(*) as count 
            FROM risk_items 
            WHERE status IS NOT NULL 
            GROUP BY status
        """))
        final_status_counts = dict(result.fetchall())
        print(f"转换后的状态值分布: {final_status_counts}")
        
        # 验证枚举类型
        result = connection.execute(text("""
            SELECT enumlabel 
            FROM pg_enum e 
            JOIN pg_type t ON e.enumtypid = t.oid 
            WHERE t.typname = 'riskstatus'
            ORDER BY e.enumsortorder
        """))
        final_enum_values = [row[0] for row in result.fetchall()]
        print(f"最终枚举值: {final_enum_values}")
        
    except Exception as e:
        print(f"转换过程中发生错误: {e}")
        # 清理可能创建的临时对象
        try:
            connection.execute(text("DROP TYPE IF EXISTS riskstatus_english CASCADE"))
        except:
            pass
        raise


def downgrade() -> None:
    """将英文枚举值转换回中文"""
    connection = op.get_bind()
    
    try:
        print("开始回滚: 将英文枚举值转换为中文")
        
        # 检查当前状态
        result = connection.execute(text("""
            SELECT status, COUNT(*) as count 
            FROM risk_items 
            WHERE status IS NOT NULL 
            GROUP BY status
        """))
        status_counts = dict(result.fetchall())
        print(f"回滚前状态值分布: {status_counts}")
        
        # 创建中文枚举类型
        chinese_enum = postgresql.ENUM(
            '未处置', '形成底稿', '人工核实', '忽略', '移交线索',
            name='riskstatus_chinese'
        )
        chinese_enum.create(connection)
        print("创建了中文枚举类型: riskstatus_chinese")
        
        # 添加临时列
        op.add_column('risk_items', sa.Column('status_temp', chinese_enum, nullable=True))
        print("添加了临时列: status_temp")
        
        # 使用CASE语句进行批量转换
        conversion_sql = text("""
            UPDATE risk_items 
            SET status_temp = CASE 
                WHEN status = 'PENDING' THEN '未处置'::riskstatus_chinese
                WHEN status = 'MANUSCRIPT' THEN '形成底稿'::riskstatus_chinese
                WHEN status = 'VERIFIED' THEN '人工核实'::riskstatus_chinese
                WHEN status = 'REJECTED' THEN '忽略'::riskstatus_chinese
                WHEN status = 'ACCEPTED' THEN '移交线索'::riskstatus_chinese
                ELSE '未处置'::riskstatus_chinese
            END
            WHERE status IS NOT NULL
        """)
        
        result = connection.execute(conversion_sql)
        print(f"回滚了 {result.rowcount} 条记录的状态值")
        
        # 处理NULL值
        result = connection.execute(text("""
            UPDATE risk_items 
            SET status_temp = '未处置'::riskstatus_chinese
            WHERE status IS NULL
        """))
        if result.rowcount > 0:
            print(f"设置了 {result.rowcount} 条NULL记录的默认值为 未处置")
        
        # 删除原status列
        op.drop_column('risk_items', 'status')
        print("删除了原status列")
        
        # 重命名临时列
        op.alter_column('risk_items', 'status_temp', new_column_name='status')
        print("重命名临时列为status")
        
        # 删除英文枚举类型
        connection.execute(text("DROP TYPE IF EXISTS riskstatus CASCADE"))
        print("删除了英文枚举类型")
        
        # 重命名中文枚举类型
        connection.execute(text("ALTER TYPE riskstatus_chinese RENAME TO riskstatus"))
        print("重命名中文枚举类型为riskstatus")
        
        # 验证回滚结果
        result = connection.execute(text("""
            SELECT status, COUNT(*) as count 
            FROM risk_items 
            WHERE status IS NOT NULL 
            GROUP BY status
        """))
        final_status_counts = dict(result.fetchall())
        print(f"回滚后的状态值分布: {final_status_counts}")
        
    except Exception as e:
        print(f"回滚过程中发生错误: {e}")
        # 清理可能创建的临时对象
        try:
            connection.execute(text("DROP TYPE IF EXISTS riskstatus_chinese CASCADE"))
        except:
            pass
        raise