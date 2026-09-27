"""merge @Olia player alias into @olia

Revision ID: 20260927_000020
Revises: 20260823_000019
Create Date: 2026-09-27 00:00:20
"""
from __future__ import annotations

from alembic import op


revision = "20260927_000020"
down_revision = "20260823_000019"
branch_labels = None
depends_on = None

SOURCE_NAME = "@Olia"
TARGET_NAME = "@olia"


def upgrade() -> None:
    source = _quote(SOURCE_NAME)
    target = _quote(TARGET_NAME)

    # These tables may contain several rows for the same player and therefore
    # do not need any conflict handling.
    for table_name in ("game_buyin_entries", "interactive_game_messages"):
        op.execute(
            f"""
            UPDATE {table_name}
            SET player_name = '{target}'
            WHERE player_name = '{source}'
            """
        )

    # Preserve both aliases' totals when they occur in the same game. A direct
    # rename would violate uq_game_player_name in that case.
    op.execute(
        f"""
        UPDATE game_players
        SET
            buyin = buyin + (
                SELECT source_row.buyin
                FROM game_players AS source_row
                WHERE source_row.game_id = game_players.game_id
                  AND source_row.player_name = '{source}'
            ),
            out = out + (
                SELECT source_row.out
                FROM game_players AS source_row
                WHERE source_row.game_id = game_players.game_id
                  AND source_row.player_name = '{source}'
            )
        WHERE player_name = '{target}'
          AND EXISTS (
              SELECT 1
              FROM game_players AS source_row
              WHERE source_row.game_id = game_players.game_id
                AND source_row.player_name = '{source}'
          )
        """
    )
    op.execute(
        f"""
        DELETE FROM game_players
        WHERE player_name = '{source}'
          AND EXISTS (
              SELECT 1
              FROM game_players AS target_row
              WHERE target_row.game_id = game_players.game_id
                AND target_row.player_name = '{target}'
          )
        """
    )
    op.execute(
        f"""
        UPDATE game_players
        SET player_name = '{target}'
        WHERE player_name = '{source}'
        """
    )

    # Saved groups have the same per-parent uniqueness constraint. Keeping the
    # lowercase member and dropping only its duplicate retains group contents.
    op.execute(
        f"""
        DELETE FROM saved_group_members
        WHERE player_name = '{source}'
          AND EXISTS (
              SELECT 1
              FROM saved_group_members AS target_row
              WHERE target_row.group_id = saved_group_members.group_id
                AND target_row.player_name = '{target}'
          )
        """
    )
    op.execute(
        f"""
        UPDATE saved_group_members
        SET player_name = '{target}'
        WHERE player_name = '{source}'
        """
    )

    # Dealer references use the same player-facing name and should follow the
    # canonical spelling as well.
    op.execute(
        f"""
        UPDATE chat_games
        SET fee_dealer_name = '{target}'
        WHERE fee_dealer_name = '{source}'
        """
    )
    op.execute(
        f"""
        UPDATE chat_fee_settings
        SET dealer_name = '{target}'
        WHERE dealer_name = '{source}'
        """
    )


def downgrade() -> None:
    # The aliases may have been merged within the same game or saved group, so
    # their original ownership cannot be reconstructed without losing data.
    pass


def _quote(value: str) -> str:
    return value.replace("'", "''")
