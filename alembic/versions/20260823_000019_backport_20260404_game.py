"""backport the missing 2026-04-04 game

Revision ID: 20260823_000019
Revises: 20260823_000018
Create Date: 2026-08-23 00:00:19
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from alembic import op
import sqlalchemy as sa


revision = "20260823_000019"
down_revision = "20260823_000018"
branch_labels = None
depends_on = None


PLAYED_AT = datetime(2026, 4, 4, 14, 38, tzinfo=timezone.utc)
CHAT_ID = -1002163414627
PLAYERS = (
    ("@ildarey737", Decimal("60.00"), Decimal("80.00")),
    ("@rudakovable", Decimal("100.00"), Decimal("0.00")),
    ("@leeroy_pk", Decimal("40.00"), Decimal("111.60")),
    ("@leks_sin", Decimal("50.00"), Decimal("100.00")),
    ("@mackie_3", Decimal("20.00"), Decimal("0.00")),
    ("@pomaxpo", Decimal("60.00"), Decimal("90.40")),
    ("@xaaru", Decimal("100.00"), Decimal("108.00")),
    ("@yakotay", Decimal("60.00"), Decimal("0.00")),
)


chat_games = sa.table(
    "chat_games",
    sa.column("id", sa.Integer()),
    sa.column("chat_id", sa.BigInteger()),
    sa.column("status", sa.String()),
    sa.column("input_mode", sa.String()),
    sa.column("interactive_phase", sa.String()),
    sa.column("created_by_telegram_user_id", sa.BigInteger()),
    sa.column("finalized_by_telegram_user_id", sa.BigInteger()),
    sa.column("finalized_at", sa.DateTime(timezone=True)),
    sa.column("fee_type", sa.String()),
    sa.column("fee_value", sa.Numeric(12, 2)),
    sa.column("fee_owner_telegram_user_id", sa.BigInteger()),
    sa.column("fee_dealer_name", sa.String()),
    sa.column("created_at", sa.DateTime(timezone=True)),
    sa.column("updated_at", sa.DateTime(timezone=True)),
)
game_players = sa.table(
    "game_players",
    sa.column("game_id", sa.Integer()),
    sa.column("player_name", sa.String()),
    sa.column("buyin", sa.Numeric(12, 2)),
    sa.column("out", sa.Numeric(12, 2)),
)


def upgrade() -> None:
    connection = op.get_bind()
    existing_game_id = connection.scalar(
        sa.select(chat_games.c.id).where(
            chat_games.c.chat_id == CHAT_ID,
            chat_games.c.status == "closed",
            chat_games.c.finalized_at == PLAYED_AT,
        )
    )
    if existing_game_id is not None:
        return

    game_id = connection.scalar(
        sa.insert(chat_games)
        .values(
            chat_id=CHAT_ID,
            status="closed",
            input_mode="manual",
            interactive_phase=None,
            created_by_telegram_user_id=None,
            finalized_by_telegram_user_id=None,
            finalized_at=PLAYED_AT,
            fee_type=None,
            fee_value=None,
            fee_owner_telegram_user_id=None,
            fee_dealer_name=None,
            created_at=PLAYED_AT,
            updated_at=PLAYED_AT,
        )
        .returning(chat_games.c.id)
    )
    if game_id is None:
        raise RuntimeError("Could not create the 2026-04-04 backport game")

    connection.execute(
        sa.insert(game_players),
        [
            {"game_id": game_id, "player_name": name, "buyin": buyin, "out": out}
            for name, buyin, out in PLAYERS
        ],
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.delete(chat_games).where(
            chat_games.c.chat_id == CHAT_ID,
            chat_games.c.status == "closed",
            chat_games.c.finalized_at == PLAYED_AT,
        )
    )
