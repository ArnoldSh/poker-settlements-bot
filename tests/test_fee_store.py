from __future__ import annotations

import importlib.util
import unittest
from decimal import Decimal


DEPENDENCIES_AVAILABLE = importlib.util.find_spec("sqlalchemy") is not None

if DEPENDENCIES_AVAILABLE:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from poker_bot.models import Base
    from poker_bot.store import DatabaseStore


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "sqlalchemy dependency is not installed in this environment")
class FeeStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(engine)
        self.store = DatabaseStore(sessionmaker(bind=engine, expire_on_commit=False))

    def test_game_copies_fee_snapshot(self) -> None:
        setting = self.store.set_chat_fee_setting(
            chat_id=-100,
            owner_telegram_user_id=42,
            fee_type="fixed_per_player",
            fee_value=Decimal("12.50"),
            dealer_name="@owner",
        )
        game = self.store.start_new_game(-100, fee_setting=setting)

        self.store.set_chat_fee_setting(
            chat_id=-100,
            owner_telegram_user_id=42,
            fee_type="fixed_per_player",
            fee_value=Decimal("5"),
            dealer_name="@owner",
        )
        saved_game = self.store.get_latest(-100)

        self.assertIsNotNone(saved_game)
        assert saved_game is not None
        self.assertEqual(saved_game.fee_type, "fixed_per_player")
        self.assertEqual(saved_game.fee_value, Decimal("12.50"))
        self.assertEqual(saved_game.fee_dealer_name, "@owner")

    def test_each_game_can_snapshot_the_admin_who_started_it(self) -> None:
        first_admin = self.store.set_chat_fee_setting(
            chat_id=-100,
            owner_telegram_user_id=42,
            fee_type="fixed_per_player",
            fee_value=Decimal("5"),
            dealer_name="@first_admin",
        )
        first_game = self.store.start_new_game(-100, fee_setting=first_admin)
        self.store.complete_game(first_game.id, finalized_by_telegram_user_id=42)

        second_admin = self.store.set_chat_fee_setting(
            chat_id=-100,
            owner_telegram_user_id=84,
            fee_type=first_admin.fee_type,
            fee_value=first_admin.fee_value,
            dealer_name="@second_admin",
        )
        second_game = self.store.start_new_game(-100, fee_setting=second_admin)

        self.assertEqual(first_game.fee_owner_telegram_user_id, 42)
        self.assertEqual(first_game.fee_dealer_name, "@first_admin")
        self.assertEqual(second_game.fee_owner_telegram_user_id, 84)
        self.assertEqual(second_game.fee_dealer_name, "@second_admin")

    def test_settings_are_separate_for_each_fee_dealer(self) -> None:
        self.store.set_chat_fee_setting(
            chat_id=-100,
            owner_telegram_user_id=42,
            fee_type="fixed_per_player",
            fee_value=Decimal("0.50"),
            dealer_name="@first_admin",
        )
        self.store.set_chat_fee_setting(
            chat_id=-100,
            owner_telegram_user_id=84,
            fee_type="fixed_per_player",
            fee_value=Decimal("10.00"),
            dealer_name="@second_admin",
        )

        settings = self.store.list_chat_fee_settings(-100)
        self.assertEqual(len(settings), 2)
        self.assertEqual(
            self.store.get_chat_fee_setting(-100, 42).fee_value,
            Decimal("0.50"),
        )
        self.assertEqual(
            self.store.get_chat_fee_setting(-100, 84).fee_value,
            Decimal("10.00"),
        )

        self.store.clear_chat_fee_setting(-100, 42)

        self.assertIsNone(self.store.get_chat_fee_setting(-100, 42))
        self.assertIsNotNone(self.store.get_chat_fee_setting(-100, 84))


if __name__ == "__main__":
    unittest.main()
