from __future__ import annotations

import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal


DEPENDENCIES_AVAILABLE = importlib.util.find_spec("sqlalchemy") is not None

if DEPENDENCIES_AVAILABLE:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from poker_bot.models import (
        Base,
        ChatGameModel,
        GameBuyinEntryModel,
        GamePlayerModel,
        InteractiveGameMessageModel,
    )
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

    def test_builds_private_user_stats_across_allowed_chats(self) -> None:
        played_at = datetime(2026, 7, 20, 18, 0, tzinfo=timezone.utc)
        with self.session_factory.begin() as session:
            for index, (chat_id, player_name, buyin, out) in enumerate(
                [
                    (-100, "@anna", 100, 150),
                    (-200, "@anna_alt", 200, 120),
                    (-300, "@anna", 100, 500),
                ]
            ):
                game = ChatGameModel(
                    chat_id=chat_id,
                    status="closed",
                    created_at=played_at + timedelta(days=index),
                    finalized_at=played_at + timedelta(days=index, hours=5),
                )
                game.players.append(GamePlayerModel(player_name=player_name, buyin=buyin, out=out))
                game.interactive_messages.append(
                    InteractiveGameMessageModel(
                        chat_id=chat_id,
                        telegram_message_id=1000 + index,
                        telegram_user_id=42,
                        player_name=player_name,
                        phase="buyin",
                        amount=buyin,
                        raw_text=str(buyin),
                    )
                )
                session.add(game)

        stats = self.store.build_user_player_stats(
            telegram_user_id=42,
            player_aliases=["@anna"],
            chat_ids={-100, -200},
            display_name="@anna",
        )

        self.assertEqual(len(stats), 1)
        anna = stats[0]
        self.assertEqual(anna.player_name, "@anna")
        self.assertEqual(anna.games_played, 2)
        self.assertEqual(anna.total_net, Decimal("-30.00"))
        self.assertEqual((anna.wins, anna.losses), (1, 1))
        self.assertEqual(anna.average_duration_minutes, 300)

    def test_builds_named_player_stats_across_all_chats(self) -> None:
        played_at = datetime(2026, 7, 20, 18, 0, tzinfo=timezone.utc)
        with self.session_factory.begin() as session:
            for index, (chat_id, player_name, out) in enumerate(
                [
                    (-100, "@anna", 150),
                    (-200, "@Anna", 80),
                    (-300, "@bob", 500),
                ]
            ):
                game = ChatGameModel(
                    chat_id=chat_id,
                    status="closed",
                    created_at=played_at + timedelta(days=index),
                    finalized_at=played_at + timedelta(days=index, hours=5),
                )
                game.players.append(GamePlayerModel(player_name=player_name, buyin=100, out=out))
                session.add(game)

        stats = self.store.build_global_player_stats("@anna")

        self.assertEqual(len(stats), 1)
        anna = stats[0]
        self.assertEqual(anna.player_name, "@anna")
        self.assertEqual(anna.games_played, 2)
        self.assertEqual(anna.total_net, Decimal("30.00"))
        self.assertEqual(
            tuple(value.date() for value in anna.game_dates),
            ((played_at + timedelta(hours=5)).date(), (played_at + timedelta(days=1, hours=5)).date()),
        )

    def test_frequent_players_are_sorted_by_shared_games_then_name(self) -> None:
        played_at = datetime(2026, 7, 1, 18, 0, tzinfo=timezone.utc)
        opponents = [
            ("@bob", "@carol", "@dave"),
            ("@bob", "@carol", "@dave"),
            ("@bob",),
            ("@bob",),
        ]
        with self.session_factory.begin() as session:
            for index, game_opponents in enumerate(opponents):
                game = ChatGameModel(
                    chat_id=-100,
                    status="closed",
                    created_at=played_at + timedelta(days=index),
                    finalized_at=played_at + timedelta(days=index, hours=5),
                )
                game.players.append(GamePlayerModel(player_name="@anna", buyin=100, out=100))
                game.players.extend(
                    GamePlayerModel(player_name=name, buyin=100, out=100)
                    for name in game_opponents
                )
                session.add(game)

        anna = next(
            entry
            for entry in self.store.build_chat_player_stats(-100)
            if entry.player_name == "@anna"
        )

        self.assertEqual(
            anna.frequent_players,
            (("@bob", 4), ("@carol", 2), ("@dave", 2)),
        )

    def test_vs_stats_include_only_games_shared_by_both_players(self) -> None:
        played_at = datetime(2026, 7, 1, 18, 0, tzinfo=timezone.utc)
        games = [
            (("@anna", 100, 150), ("@bob", 100, 50)),
            (("@anna", 200, 160), ("@bob", 200, 240)),
            (("@anna", 100, 500), ("@carol", 500, 100)),
        ]
        with self.session_factory.begin() as session:
            for index, players in enumerate(games):
                game = ChatGameModel(
                    chat_id=-100,
                    status="closed",
                    created_at=played_at + timedelta(days=index),
                    finalized_at=played_at + timedelta(days=index, hours=5),
                )
                game.players.extend(
                    GamePlayerModel(player_name=name, buyin=buyin, out=out)
                    for name, buyin, out in players
                )
                session.add(game)

        vs = self.store.build_chat_vs_stats(-100, "@anna", "@bob")

        self.assertEqual(vs.games_played, 2)
        self.assertEqual(vs.first.total_buyin, Decimal("300.00"))
        self.assertEqual(vs.first.total_out, Decimal("310.00"))
        self.assertEqual(vs.first.total_net, Decimal("10.00"))
        self.assertEqual(vs.first.average_net, Decimal("5.00"))
        self.assertEqual(vs.second.total_net, Decimal("-10.00"))
        self.assertEqual(vs.second.average_net, Decimal("-5.00"))


if __name__ == "__main__":
    unittest.main()
