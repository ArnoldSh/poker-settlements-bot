from __future__ import annotations

import unittest
from decimal import Decimal

from poker_bot.ai_commentary import AiCommentaryService, build_game_payload
from poker_bot.domain import Game, Player, Transfer
from poker_bot.store import GameSession, PlayerStatsEntry


class AiCommentaryTests(unittest.TestCase):
    def test_payload_compares_current_game_with_history_before_it(self) -> None:
        session = GameSession(
            id=7,
            chat_id=-100,
            status="closed",
            input_mode="manual",
            interactive_phase=None,
            game=Game(players={"@anna": Player("@anna", Decimal("100"), Decimal("180"))}),
        )
        stats = [
            PlayerStatsEntry(
                player_name="@anna",
                games_played=3,
                total_net=Decimal("50"),
                average_net=Decimal("16.67"),
                wins=2,
                losses=1,
            )
        ]

        payload = build_game_payload(
            session,
            stats,
            [Transfer("@bob", "@anna", Decimal("80"))],
            None,
        )

        player = payload["players"][0]
        self.assertEqual(player["current"]["net"], "80.00")
        self.assertEqual(player["history_before_this_game"]["games"], 2)
        self.assertEqual(player["history_before_this_game"]["total_net"], "-30.00")
        self.assertEqual(payload["transfers"][0]["amount"], "80.00")

    def test_service_starts_disabled_and_can_be_toggled(self) -> None:
        service = AiCommentaryService(None, "https://example.test", "test", 1)

        self.assertFalse(service.enabled)
        self.assertFalse(service.configured)
        service.set_enabled(True)
        self.assertTrue(service.enabled)


if __name__ == "__main__":
    unittest.main()
