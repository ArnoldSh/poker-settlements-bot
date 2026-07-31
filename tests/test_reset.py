from __future__ import annotations

import importlib.util
import unittest
from types import SimpleNamespace
from unittest.mock import patch


DEPENDENCIES_AVAILABLE = importlib.util.find_spec("sqlalchemy") is not None

if DEPENDENCIES_AVAILABLE:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from poker_bot.handlers import _can_reset_game
    from poker_bot.models import Base, ChatGameModel
    from poker_bot.store import DatabaseStore


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "sqlalchemy dependency is not installed in this environment")
class ResetAuthorizationTests(unittest.TestCase):
    def test_only_active_subscription_owner_can_reset(self) -> None:
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=42),
            effective_chat=SimpleNamespace(id=-100),
        )
        billing = SimpleNamespace(user_owns_active_chat_subscription=lambda chat_id, user_id: (chat_id, user_id) == (-100, 42))
        entitlements = SimpleNamespace(is_super_admin=lambda _user_id: False)
        services = SimpleNamespace(billing=billing, entitlements=entitlements)

        with patch("poker_bot.handlers.get_services", return_value=services):
            self.assertTrue(_can_reset_game(update))

        billing.user_owns_active_chat_subscription = lambda _chat_id, _user_id: False
        with patch("poker_bot.handlers.get_services", return_value=services):
            self.assertFalse(_can_reset_game(update))

    def test_environment_super_admin_can_reset(self) -> None:
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=1),
            effective_chat=SimpleNamespace(id=-100),
        )
        services = SimpleNamespace(
            billing=SimpleNamespace(user_owns_active_chat_subscription=lambda _chat_id, _user_id: False),
            entitlements=SimpleNamespace(is_super_admin=lambda user_id: user_id == 1),
        )

        with patch("poker_bot.handlers.get_services", return_value=services):
            self.assertTrue(_can_reset_game(update))


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "sqlalchemy dependency is not installed in this environment")
class ResetChatIsolationTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(engine)
        self.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
        self.store = DatabaseStore(self.session_factory)
        with self.session_factory.begin() as session:
            game = ChatGameModel(chat_id=-100, status="closed")
            session.add(game)
            session.flush()
            self.game_id = game.id

    def test_cannot_mark_game_from_another_chat(self) -> None:
        result = self.store.mark_game_invalid(-200, self.game_id)

        self.assertIsNone(result)
        with self.session_factory() as session:
            self.assertEqual(session.get(ChatGameModel, self.game_id).status, "closed")

    def test_can_mark_game_from_current_chat(self) -> None:
        result = self.store.mark_game_invalid(-100, self.game_id)

        self.assertIsNotNone(result)
        self.assertEqual(result.status, "invalid")


if __name__ == "__main__":
    unittest.main()
