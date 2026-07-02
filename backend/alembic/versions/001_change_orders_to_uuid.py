"""Change orders.id to UUID

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop foreign key constraint first
    op.drop_constraint('order_items_order_id_fkey', 'order_items', type_='foreignkey', if_exists=True)
    
    # Drop the tables (data will be lost - this is for development)
    # In production, you'd want to migrate the data first
    op.drop_table('order_items')
    op.drop_table('orders')
    
    # Recreate orders table with UUID
    op.create_table(
        'orders',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.String(255), nullable=False),
        sa.Column('total', sa.Numeric(10, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'])
    )
    
    # Recreate order_items table with UUID order_id
    op.create_table(
        'order_items',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('order_id', postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('price', sa.Numeric(10, 2), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'])
    )


def downgrade() -> None:
    # This is a complex downgrade - we'll need to convert UUIDs back to integers
    # For safety, we'll just drop and recreate the tables
    # In production, you'd want a more careful migration
    
    # Drop foreign key
    op.drop_constraint('order_items_order_id_fkey', 'order_items', type_='foreignkey')
    
    # Change orders.id back to SERIAL
    op.drop_constraint('orders_pkey', 'orders', type_='primary')
    op.alter_column('orders', 'id', type_=sa.Integer(), postgresql_using='id::integer')
    op.create_primary_key('orders_pkey', 'orders', ['id'])
    
    # Change order_items.order_id back to INTEGER
    op.alter_column('order_items', 'order_id', type_=sa.Integer(), postgresql_using='order_id::integer')
    
    # Recreate foreign key
    op.create_foreign_key(
        'order_items_order_id_fkey',
        'order_items', 'orders',
        ['order_id'], ['id']
    )
