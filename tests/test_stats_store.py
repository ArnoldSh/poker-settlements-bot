from __future__ import annotations

import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal


DEPENDENCIES_AVAILABLE = importlib.util.find_spec("sqlalchemy") is not None

if DEPENDENCIES_AVAILABLE:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from poker_bot.models import Base, ChatGameModel, GameBuyinEntryModel, GamePlayerModel
    from poker_bot.store import DatabaseStore


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "sqlalchemy dependency is not installed in this environment")
class PlayerStatsStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(engine)
        self.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
        self.store = DatabaseStore(self.session_factory)

    def test_builds_extended_stats_from_closed_games(self) -> None:
        base = datetime(2026, 7, 1, 18, 0, tzinfo=timezone.utc)
        games = [
            (Decimal("100"), Decimal("50"), [Decimal("50"), Decimal("50")]),
            (Decimal("100"), Decimal("220"), [Decimal("100")]),
            (Decimal("200"), Decimal("110"), [Decimal("100"), Decimal("100")]),
        ]
        with self.session_factory.begin() as session:
            for index, (buyin, out, entries) in enumerate(games):
                created_at = base + timedelta(days=index)
                game = ChatGameModel(
                    chat_id=-100,
                    status="closed",
                    created_at=created_at,
                    finalized_at=created_at + timedelta(hours=4 + index),
                )
                game.players.extend(
                    [
                        GamePlayerModel(player_name="@anna", buyin=buyin, out=out),
                        GamePlayerModel(player_name="@bob", buyin=out, out=buyin),
                    ]
                )
                game.buyin_entries.extend(
                    GameBuyinEntryModel(player_name="@anna", amount=amount, source="manual")
                    for amount in entries
                )
                session.add(game)

        stats = self.store.build_chat_player_stats(-100)
        anna = next(entry for entry in stats if entry.player_name == "@anna")

        self.assertEqual(anna.games_played, 3)
        self.assertEqual((anna.wins, anna.losses, anna.draws), (1, 2, 0))
        self.assertEqual(anna.total_net, Decimal("-20.00"))
        self.assertEqual(anna.max_win, Decimal("120.00"))
        self.assertEqual(anna.max_loss, Decimal("-90.00"))
        self.assertEqual(anna.total_buyin, Decimal("400.00"))
        self.assertEqual(anna.max_buyin, Decimal("200.00"))
        self.assertEqual(anna.max_single_buyin, Decimal("100.00"))
        self.assertEqual(anna.buyin_entries, 5)
        self.assertEqual(anna.rebuys, 2)
        self.assertEqual(anna.average_duration_minutes, 300)
        self.assertEqual(anna.duration_games_count, 3)
        self.assertEqual(anna.min_duration_minutes, 240)
        self.assertEqual(anna.max_duration_minutes, 360)
        self.assertEqual(anna.first_loss_amount, Decimal("-50.00"))
        self.assertEqual(anna.first_win_amount, Decimal("120.00"))
        self.assertEqual(anna.last_loss_amount, Decimal("-90.00"))
        self.assertEqual(anna.last_game_amount, Decimal("-90.00"))

    def test_excludes_imported_games_with_unknown_duration(self) -> None:
        played_at = datetime(2026, 7, 10, 18, 0, tzinfo=timezone.utc)
        imported_at = played_at - timedelta(days=100)
        with self.session_factory.begin() as session:
            real_game = ChatGameModel(
                chat_id=-100,
                status="closed",
                created_at=played_at,
                finalized_at=played_at + timedelta(hours=6),
            )
            real_game.players.append(GamePlayerModel(player_name="@anna", buyin=100, out=120))
            imported_game = ChatGameModel(
                chat_id=-100,
                status="closed",
                created_at=imported_at,
                finalized_at=imported_at + timedelta(minutes=1),
            )
            imported_game.players.append(GamePlayerModel(player_name="@anna", buyin=100, out=80))
            # The historical game is deliberately inserted second: its database
            # ID is newer even though its play date is older.
            session.add_all((real_game, imported_game))

        anna = self.store.build_chat_player_stats(-100)[0]

        self.assertEqual(anna.games_played, 2)
        self.assertEqual(anna.duration_games_count, 1)
        self.assertEqual(anna.average_duration_minutes, 360)
        self.assertEqual(anna.min_duration_minutes, 360)
        self.assertEqual(anna.max_duration_minutes, 360)
        self.assertEqual(anna.first_played_at.date(), imported_at.date())
        self.assertEqual(anna.last_played_at.date(), (played_at + timedelta(hours=6)).date())
        self.assertEqual(anna.first_loss_at.date(), imported_at.date())
        self.assertEqual(anna.last_win_at.date(), (played_at + timedelta(hours=6)).date())
        self.assertEqual(anna.last_game_amount, Decimal("20.00"))


if __name__ == "__main__":
    unittest.main()
