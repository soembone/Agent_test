"""update_risk_status_enum_add_accepted

Revision ID: 142f701c767d
Revises: 91c6ff9a04a3
Create Date: 2025-06-04 22:33:56.934214

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '142f701c767d'
down_revision: Union[str, None] = '91c6ff9a04a3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # 创建新的枚举类型
    new_enum = postgresql.ENUM(
        '未处置', '形成底稿', '人工核实', '忽略', '移交线索',
        name='riskstatus_new'
    )
    new_enum.create(op.get_bind())
    
    # 添加临时列
    op.add_column('risk_items', sa.Column('status_temp', new_enum))
    
    # 转换数据：英文值映射到中文值
    op.execute("""
        UPDATE risk_items 
        SET status_temp = CASE 
            WHEN status::text = 'PENDING' THEN '未处置'::riskstatus_new
            WHEN status::text = 'MANUSCRIPT' THEN '形成底稿'::riskstatus_new
            WHEN status::text = 'VERIFIED' THEN '人工核实'::riskstatus_new
            WHEN status::text = 'REJECTED' THEN '忽略'::riskstatus_new
            WHEN status::text = 'ACCEPTED' THEN '移交线索'::riskstatus_new
            ELSE '未处置'::riskstatus_new
        END
    """)
    
    # 删除原列
    op.drop_column('risk_items', 'status')
    
    # 重命名临时列
    op.alter_column('risk_items', 'status_temp', new_column_name='status')
    
    # 删除旧的枚举类型
    op.execute("DROP TYPE IF EXISTS riskstatus CASCADE")
    
    # 重命名新枚举类型
    op.execute("ALTER TYPE riskstatus_new RENAME TO riskstatus")

def downgrade():
    # 创建旧的枚举类型
    old_enum = postgresql.ENUM(
        'PENDING', 'MANUSCRIPT', 'VERIFIED', 'REJECTED', 'ACCEPTED',
        name='riskstatus_old'
    )
    old_enum.create(op.get_bind())
    
    # 添加临时列
    op.add_column('risk_items', sa.Column('status_temp', old_enum))
    
    # 转换数据：中文值映射回英文值
    op.execute("""
        UPDATE risk_items 
        SET status_temp = CASE 
            WHEN status::text = '未处置' THEN 'PENDING'::riskstatus_old
            WHEN status::text = '形成底稿' THEN 'MANUSCRIPT'::riskstatus_old
            WHEN status::text = '人工核实' THEN 'VERIFIED'::riskstatus_old
            WHEN status::text = '忽略' THEN 'REJECTED'::riskstatus_old
            WHEN status::text = '移交线索' THEN 'ACCEPTED'::riskstatus_old
            ELSE 'PENDING'::riskstatus_old
        END
    """)
    
    # 删除原列
    op.drop_column('risk_items', 'status')
    
    # 重命名临时列
    op.alter_column('risk_items', 'status_temp', new_column_name='status')
    
    # 删除新的枚举类型
    op.execute("DROP TYPE riskstatus CASCADE")
    
    # 重命名旧枚举类型
    op.execute("ALTER TYPE riskstatus_old RENAME TO riskstatus")