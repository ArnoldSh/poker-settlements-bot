from __future__ import annotations

import importlib.util
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch


DEPENDENCIES_AVAILABLE = all(
    importlib.util.find_spec(module) is not None
    for module in ("sqlalchemy", "stripe", "telegram")
)

if DEPENDENCIES_AVAILABLE:
    from poker_bot.handlers import stats_cmd


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "bot dependencies are not installed in this environment")
class PrivateStatsTests(unittest.IsolatedAsyncioTestCase):
    async def test_private_stats_aggregate_only_active_subscription_chats(self) -> None:
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=42, username="anna", first_name="Anna"),
            effective_chat=SimpleNamespace(id=42, type="private"),
            effective_message=message,
        )
        context = SimpleNamespace(args=[])
        billing = SimpleNamespace(
            ensure_user=Mock(),
            chat_has_active_subscription=lambda chat_id: chat_id == -100,
        )
        store = SimpleNamespace(
            list_known_group_chat_ids=Mock(return_value=[-100, -200]),
            build_user_player_stats=Mock(return_value=[]),
        )
        services = SimpleNamespace(
            billing=billing,
            store=store,
            entitlements=SimpleNamespace(is_super_admin=lambda _user_id: False),
        )

        with patch("poker_bot.handlers.get_services", return_value=services):
            await stats_cmd(update, context)

        store.build_user_player_stats.assert_called_once_with(
            telegram_user_id=42,
            player_aliases=["@anna", "@user_42"],
            chat_ids={-100},
            display_name="@anna",
        )
        message.reply_text.assert_awaited_once()

    async def test_private_stats_admin_bypasses_chat_subscription_filter(self) -> None:
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=1, username="admin", first_name="Admin"),
            effective_chat=SimpleNamespace(id=1, type="private"),
            effective_message=message,
        )
        billing = SimpleNamespace(
            ensure_user=Mock(),
            chat_has_active_subscription=Mock(return_value=False),
        )
        store = SimpleNamespace(
            list_known_group_chat_ids=Mock(return_value=[-100, -200]),
            build_user_player_stats=Mock(return_value=[]),
        )
        services = SimpleNamespace(
            billing=billing,
            store=store,
            entitlements=SimpleNamespace(is_super_admin=lambda user_id: user_id == 1),
        )

        with patch("poker_bot.handlers.get_services", return_value=services):
            await stats_cmd(update, SimpleNamespace(args=[]))

        store.build_user_player_stats.assert_called_once_with(
            telegram_user_id=1,
            player_aliases=["@admin", "@user_1"],
            chat_ids={-100, -200},
            display_name="@admin",
        )
        billing.chat_has_active_subscription.assert_not_called()


if __name__ == "__main__":
    unittest.main()
