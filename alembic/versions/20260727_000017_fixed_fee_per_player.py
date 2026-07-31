"""switch game fee to a fixed amount per payer

Revision ID: 20260727_000017
Revises: 20260727_000016
Create Date: 2026-07-27 00:00:17
"""
from __future__ import annotations

from alembic import op


revision = "20260727_000017"
down_revision = "20260727_000016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Old values represented either a percentage of the pot or one total
    # amount for the game. Neither can be safely reinterpreted as an amount
    # per payer, so every dealer must explicitly configure the new fee.
    op.execute("DELETE FROM chat_fee_settings")
    op.execute(
        """
        UPDATE chat_games
        SET fee_type = NULL,
            fee_value = NULL,
            fee_owner_telegram_user_id = NULL,
            fee_dealer_name = NULL
        WHERE status = 'open'
        """
    )


def downgrade() -> None:
    # Cleared fee settings cannot be reconstructed without changing billing
    # semantics, so downgrade intentionally leaves them disabled.
    pass
