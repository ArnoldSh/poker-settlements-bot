from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


DEPENDENCIES_AVAILABLE = (
    importlib.util.find_spec("alembic") is not None
    and importlib.util.find_spec("sqlalchemy") is not None
)

if DEPENDENCIES_AVAILABLE:
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from poker_bot.models import (
        Base,
        ChatFeeSettingModel,
        ChatGameModel,
        GameBuyinEntryModel,
        GamePlayerModel,
        InteractiveGameMessageModel,
        SavedGroupMemberModel,
        SavedGroupModel,
    )


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "migration dependencies are not installed")
class MergeOliaMigrationTests(unittest.TestCase):
    def test_merges_aliases_and_preserves_totals(self) -> None:
        engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(engine)
        session_factory = sessionmaker(bind=engine, expire_on_commit=False)

        with session_factory.begin() as session:
            merged_game = ChatGameModel(chat_id=-100, status="closed")
            merged_game.players.extend(
                (
                    GamePlayerModel(player_name="@olia", buyin=100, out=120),
                    GamePlayerModel(player_name="@Olia", buyin=50, out=30),
                )
            )
            merged_game.buyin_entries.append(
                GameBuyinEntryModel(player_name="@Olia", amount=50, source="manual")
            )
            merged_game.interactive_messages.append(
                InteractiveGameMessageModel(
                    chat_id=-100,
                    telegram_message_id=1,
                    telegram_user_id=42,
                    player_name="@Olia",
                    phase="out",
                    amount=30,
                    raw_text="30",
                )
            )

            renamed_game = ChatGameModel(
                chat_id=-100,
                status="closed",
                fee_dealer_name="@Olia",
            )
            renamed_game.players.append(
                GamePlayerModel(player_name="@Olia", buyin=80, out=100)
            )

            duplicate_group = SavedGroupModel(owner_telegram_user_id=42, name="both")
            duplicate_group.members.extend(
                (
                    SavedGroupMemberModel(player_name="@olia"),
                    SavedGroupMemberModel(player_name="@Olia"),
                )
            )
            renamed_group = SavedGroupModel(owner_telegram_user_id=42, name="uppercase")
            renamed_group.members.append(SavedGroupMemberModel(player_name="@Olia"))

            session.add_all(
                (
                    merged_game,
                    renamed_game,
                    duplicate_group,
                    renamed_group,
                    ChatFeeSettingModel(
                        chat_id=-100,
                        owner_telegram_user_id=42,
                        fee_type="fixed_per_player",
                        fee_value=5,
                        dealer_name="@Olia",
                    ),
                )
            )

        migration_path = (
            Path(__file__).parents[1]
            / "alembic"
            / "versions"
            / "20260927_000020_merge_olia_player_aliases.py"
        )
        spec = importlib.util.spec_from_file_location("merge_olia_migration", migration_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)

        with engine.begin() as connection:
            migration.op = Operations(MigrationContext.configure(connection))
            migration.upgrade()

        with session_factory() as session:
            players = session.scalars(
                select(GamePlayerModel).order_by(GamePlayerModel.game_id)
            ).all()
            self.assertEqual(
                [(row.player_name, float(row.buyin), float(row.out)) for row in players],
                [("@olia", 150.0, 150.0), ("@olia", 80.0, 100.0)],
            )
            self.assertEqual(
                {row.player_name for row in session.scalars(select(GameBuyinEntryModel))},
                {"@olia"},
            )
            self.assertEqual(
                {row.player_name for row in session.scalars(select(InteractiveGameMessageModel))},
                {"@olia"},
            )
            self.assertEqual(
                [
                    row.player_name
                    for row in session.scalars(
                        select(SavedGroupMemberModel).order_by(SavedGroupMemberModel.group_id)
                    )
                ],
                ["@olia", "@olia"],
            )
            self.assertEqual(
                {row.fee_dealer_name for row in session.scalars(select(ChatGameModel))},
                {None, "@olia"},
            )
            self.assertEqual(
                session.scalar(select(ChatFeeSettingModel.dealer_name)),
                "@olia",
            )

        engine.dispose()


if __name__ == "__main__":
    unittest.main()
