"""工作向导与审查会话合并

Revision ID: 9efc99f7971a
Revises: 9fc50c97ac79
Create Date: 2025-07-08 14:21:26.134930

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '9efc99f7971a'
down_revision: Union[str, None] = '9fc50c97ac79'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # 1. 添加 setting_json 字段到 review_sessions 表
    op.add_column('review_sessions', sa.Column('setting_json', postgresql.JSON(astext_type=sa.Text()), nullable=True, comment='设置向导内容JSON数据'))
    
    # 2. 迁移现有数据
    
    # 3. 删除 setting_guide 表
    op.drop_table('setting_guide')


def downgrade():
    # 1. 重新创建 setting_guide 表
    op.create_table('setting_guide',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('settings_json', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text("date_trunc('second', now())"), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text("date_trunc('second', now())"), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # 2. 从 review_sessions 表删除 setting_json 字段
    op.drop_column('review_sessions', 'setting_json')
