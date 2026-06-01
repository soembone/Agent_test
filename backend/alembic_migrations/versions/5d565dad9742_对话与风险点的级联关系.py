"""对话与风险点的级联关系

Revision ID: 5d565dad9742
Revises: f06a49be842a
Create Date: 2025-05-26 01:02:17.925569

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5d565dad9742'
down_revision: Union[str, None] = 'f06a49be842a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 删除现有的外键约束
    op.drop_constraint('risk_items_conversation_id_fkey', 'risk_items', type_='foreignkey')
    
    # 重新创建外键约束，添加级联删除
    op.create_foreign_key(
        'risk_items_conversation_id_fkey',
        'risk_items', 
        'conversations',
        ['conversation_id'], 
        ['id'],
        ondelete='CASCADE'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # 删除带级联删除的外键约束
    op.drop_constraint('risk_items_conversation_id_fkey', 'risk_items', type_='foreignkey')
    
    # 恢复原来的外键约束（不带级联删除）
    op.create_foreign_key(
        'risk_items_conversation_id_fkey',
        'risk_items', 
        'conversations',
        ['conversation_id'], 
        ['id']
    )