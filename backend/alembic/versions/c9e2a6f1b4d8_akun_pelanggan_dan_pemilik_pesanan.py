"""Akun pelanggan dan kepemilikan pesanan.

Revision ID: c9e2a6f1b4d8
Revises: f7c2a9d4e6b1
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c9e2a6f1b4d8"
down_revision: Union[str, Sequence[str], None] = "f7c2a9d4e6b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pelanggan",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nama", sa.String(length=60), nullable=False),
        sa.Column("no_telepon", sa.String(length=20), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pelanggan_id", "pelanggan", ["id"], unique=False)
    op.create_index("ix_pelanggan_no_telepon", "pelanggan", ["no_telepon"], unique=True)
    op.add_column("orders", sa.Column("customer_id", sa.Integer(), nullable=True))
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"], unique=False)
    op.create_foreign_key(
        "fk_orders_customer_id_pelanggan", "orders", "pelanggan", ["customer_id"], ["id"], ondelete="SET NULL"
    )


def downgrade() -> None:
    op.drop_constraint("fk_orders_customer_id_pelanggan", "orders", type_="foreignkey")
    op.drop_index("ix_orders_customer_id", table_name="orders")
    op.drop_column("orders", "customer_id")
    op.drop_index("ix_pelanggan_no_telepon", table_name="pelanggan")
    op.drop_index("ix_pelanggan_id", table_name="pelanggan")
    op.drop_table("pelanggan")
