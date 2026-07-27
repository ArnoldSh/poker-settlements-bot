"""add per-chat fee settings and per-game fee snapshots

Revision ID: 20260727_000015
Revises: 20260523_000014
Create Date: 2026-07-27 00:00:15
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260727_000015"
down_revision = "20260523_000014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chat_fee_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("owner_telegram_user_id", sa.BigInteger(), nullable=False),
        sa.Column("fee_type", sa.String(length=16), nullable=False),
        sa.Column("fee_value", sa.Numeric(12, 2), nullable=False),
        sa.Column("dealer_name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_chat_fee_settings_chat_id", "chat_fee_settings", ["chat_id"], unique=True)
    op.create_index(
        "ix_chat_fee_settings_owner_telegram_user_id",
        "chat_fee_settings",
        ["owner_telegram_user_id"],
    )
    op.add_column("chat_games", sa.Column("fee_type", sa.String(length=16), nullable=True))
    op.add_column("chat_games", sa.Column("fee_value", sa.Numeric(12, 2), nullable=True))
    op.add_column("chat_games", sa.Column("fee_owner_telegram_user_id", sa.BigInteger(), nullable=True))
    op.add_column("chat_games", sa.Column("fee_dealer_name", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("chat_games", "fee_dealer_name")
    op.drop_column("chat_games", "fee_owner_telegram_user_id")
    op.drop_column("chat_games", "fee_value")
    op.drop_column("chat_games", "fee_type")
    op.drop_index("ix_chat_fee_settings_owner_telegram_user_id", table_name="chat_fee_settings")
    op.drop_index("ix_chat_fee_settings_chat_id", table_name="chat_fee_settings")
    op.drop_table("chat_fee_settings")
