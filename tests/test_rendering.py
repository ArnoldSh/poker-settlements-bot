from __future__ import annotations

import importlib.util
import unittest
from datetime import datetime, timezone
from decimal import Decimal

DEPENDENCIES_AVAILABLE = importlib.util.find_spec("sqlalchemy") is not None

if DEPENDENCIES_AVAILABLE:
    from poker_bot.rendering import (
        render_player_stats,
        render_stats,
        render_stats_basic,
        render_stats_help,
        render_vs_stats,
    )
    from poker_bot.store import PlayerStatsEntry, VsPlayerStats, VsStatsEntry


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

        self.assertTrue(text.startswith("<pre>СТАТИСТИКА ЧАТА\n\n"))
        self.assertIn("СТАТИСТИКА ЧАТА", text)
        self.assertIn("Win/Lose", text)
        self.assertIn("Winrate", text)
        self.assertIn("3/2", text)
        self.assertIn("60,0%", text)
        self.assertTrue(text.endswith("</pre>"))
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
                frequent_players=(("@bob", 8), ("@carol", 5)),
            )
        )

        self.assertIn("Win / Lose / Draw", text)
        self.assertIn("Winrate", text)
        self.assertIn("Max win", text)
        self.assertIn("Max lose", text)
        self.assertIn("Max разовый buy-in", text)
        self.assertIn("Первая игра", text)
        self.assertLess(text.index("@bob"), text.index("@carol"))
        self.assertIn("8 совместных игр", text)
        self.assertTrue(text.startswith("<pre>"))
        self.assertTrue(text.endswith("</pre>"))
        self.assertNotIn("```", text)

    def test_admin_player_stats_include_every_game_date(self) -> None:
        first_game = datetime(2026, 7, 20, tzinfo=timezone.utc)
        second_game = datetime(2026, 7, 25, tzinfo=timezone.utc)
        entry = PlayerStatsEntry(
            player_name="@anna",
            games_played=2,
            total_net=Decimal("20.00"),
            average_net=Decimal("10.00"),
            wins=1,
            losses=1,
            game_dates=(first_game, second_game),
        )

        regular_text = render_player_stats(entry)
        admin_text = render_player_stats(entry, include_game_dates=True)

        self.assertNotIn("ДАТЫ ВСЕХ ИГР", regular_text)
        self.assertIn("ДАТЫ ВСЕХ ИГР", admin_text)
        self.assertIn("1. 20.07.2026", admin_text)
        self.assertIn("2. 25.07.2026", admin_text)

    def test_stats_escape_player_names_for_telegram_html(self) -> None:
        entry = PlayerStatsEntry(
            player_name="<dealer&owner>",
            games_played=1,
            total_net=Decimal("0.00"),
            average_net=Decimal("0.00"),
            wins=0,
            losses=0,
        )

        chat_text = render_stats([entry])
        player_text = render_player_stats(entry)

        self.assertIn("&lt;dealer&amp;", chat_text)
        self.assertIn("&lt;dealer&amp;owner&gt;", player_text)
        self.assertNotIn("<dealer", chat_text)
        self.assertNotIn("<dealer", player_text)

    def test_renders_vs_money_comparison(self) -> None:
        text = render_vs_stats(
            VsStatsEntry(
                games_played=2,
                first=VsPlayerStats("@anna", Decimal("300"), Decimal("310"), Decimal("10"), Decimal("5")),
                second=VsPlayerStats("@bob", Decimal("300"), Decimal("290"), Decimal("-10"), Decimal("-5")),
            )
        )

        self.assertIn("Общих игр: 2", text)
        self.assertIn("+10,00 €", text)
        self.assertIn("-10,00 €", text)
        self.assertIn("@anna выше на 20,00 €", text)

    def test_stats_help_explains_all_sections_and_fits_telegram_limit(self) -> None:
        text = render_stats_help()

        for value in ("Winrate", "Profit factor", "ROI", "Rebuys", "Длительность учтена", "VS-статистика"):
            self.assertIn(value, text)
        self.assertLessEqual(len(text), 4096)


if __name__ == "__main__":
    unittest.main()
