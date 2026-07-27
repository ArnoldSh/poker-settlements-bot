"""store fee settings per chat owner

Revision ID: 20260727_000016
Revises: 20260727_000015
Create Date: 2026-07-27 00:00:16
"""
from __future__ import annotations

from alembic import op


revision = "20260727_000016"
down_revision = "20260727_000015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_chat_fee_settings_chat_id", table_name="chat_fee_settings")
    op.create_index("ix_chat_fee_settings_chat_id", "chat_fee_settings", ["chat_id"], unique=False)
    op.create_unique_constraint(
        "uq_chat_fee_setting_chat_owner",
        "chat_fee_settings",
        ["chat_id", "owner_telegram_user_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_chat_fee_setting_chat_owner", "chat_fee_settings", type_="unique")
    op.drop_index("ix_chat_fee_settings_chat_id", table_name="chat_fee_settings")
    op.create_index("ix_chat_fee_settings_chat_id", "chat_fee_settings", ["chat_id"], unique=True)
