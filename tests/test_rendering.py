from __future__ import annotations

import importlib.util
import unittest
from datetime import datetime, timezone
from decimal import Decimal

DEPENDENCIES_AVAILABLE = importlib.util.find_spec("sqlalchemy") is not None

if DEPENDENCIES_AVAILABLE:
    from poker_bot.rendering import render_player_stats, render_stats, render_stats_basic
    from poker_bot.store import PlayerStatsEntry


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "sqlalchemy dependency is not installed in this environment")
class RenderingStatsTests(unittest.TestCase):
    def test_render_stats_uses_agreed_text_table(self) -> None:
        text = render_stats(
            [
                PlayerStatsEntry(
                    player_name="@leeroy_pk",
                    games_played=5,
                    total_net=Decimal("74.00"),
                    average_net=Decimal("14.80"),
                    wins=3,
                    losses=2,
                )
            ]
        )

        self.assertTrue(text.startswith("СТАТИСТИКА ЧАТА\n\n"))
        self.assertIn("СТАТИСТИКА ЧАТА", text)
        self.assertIn("Win/Lose", text)
        self.assertIn("Winrate", text)
        self.assertIn("3/2", text)
        self.assertIn("60,0%", text)
        self.assertNotIn("<pre>", text)
        self.assertNotIn("<b>", text)
        self.assertNotIn("```", text)

    def test_render_stats_basic_uses_same_text_table(self) -> None:
        entry = PlayerStatsEntry(
            player_name="@naydaan",
            games_played=4,
            total_net=Decimal("-22.30"),
            average_net=Decimal("-5.58"),
            wins=1,
            losses=3,
        )

        self.assertEqual(render_stats_basic([entry]), render_stats([entry]))

    def test_render_player_stats_includes_extended_metrics(self) -> None:
        played_at = datetime(2026, 7, 25, tzinfo=timezone.utc)
        text = render_player_stats(
            PlayerStatsEntry(
                player_name="@anna",
                games_played=5,
                total_net=Decimal("20.00"),
                average_net=Decimal("4.00"),
                wins=2,
                losses=3,
                total_buyin=Decimal("1000.00"),
                average_buyin=Decimal("200.00"),
                max_single_buyin=Decimal("100.00"),
                max_win=Decimal("120.00"),
                max_loss=Decimal("-90.00"),
                first_played_at=played_at,
                last_played_at=played_at,
                last_game_amount=Decimal("-90.00"),
            )
        )

        self.assertIn("Win / Lose / Draw", text)
        self.assertIn("Winrate", text)
        self.assertIn("Max win", text)
        self.assertIn("Max lose", text)
        self.assertIn("Max разовый buy-in", text)
        self.assertIn("Первая игра", text)
        self.assertNotIn("<pre>", text)
        self.assertNotIn("```", text)


if __name__ == "__main__":
    unittest.main()
