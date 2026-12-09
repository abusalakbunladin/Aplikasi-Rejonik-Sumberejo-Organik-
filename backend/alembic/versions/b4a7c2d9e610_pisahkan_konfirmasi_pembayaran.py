"""Pisahkan status konfirmasi alamat dan pembayaran.

Revision ID: b4a7c2d9e610
Revises: d7e4a9c1f3b2
"""
from alembic import op
import sqlalchemy as sa

revision = "b4a7c2d9e610"
down_revision = "d7e4a9c1f3b2"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("orders", sa.Column("status_pembayaran", sa.String(length=20), nullable=False, server_default="menunggu"))
    # Semua pesanan lama dimulai sebagai menunggu verifikasi pembayaran karena status lama hanya
    # merekam konfirmasi pesanan/alamat, bukan bukti bahwa pembayaran sudah diterima admin.

def downgrade():
    op.drop_column("orders", "status_pembayaran")
