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
    from poker_bot.store import VsPlayerStats, VsStatsEntry
    from decimal import Decimal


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

    async def test_admin_can_request_player_stats_across_all_chats(self) -> None:
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=1, username="admin", first_name="Admin"),
            effective_chat=SimpleNamespace(id=1, type="private"),
            effective_message=message,
        )
        store = SimpleNamespace(
            build_global_player_stats=Mock(return_value=[]),
        )
        services = SimpleNamespace(
            billing=SimpleNamespace(ensure_user=Mock()),
            store=store,
            entitlements=SimpleNamespace(is_super_admin=lambda user_id: user_id == 1),
        )

        with patch("poker_bot.handlers.get_services", return_value=services):
            await stats_cmd(update, SimpleNamespace(args=["anna"]))

        store.build_global_player_stats.assert_called_once_with("@anna")
        message.reply_text.assert_awaited_once()

    async def test_non_admin_cannot_request_another_player_in_private_chat(self) -> None:
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=42, username="anna", first_name="Anna"),
            effective_chat=SimpleNamespace(id=42, type="private"),
            effective_message=message,
        )
        store = SimpleNamespace(
            list_known_group_chat_ids=Mock(return_value=[]),
            build_user_player_stats=Mock(return_value=[]),
            build_global_player_stats=Mock(),
        )
        services = SimpleNamespace(
            billing=SimpleNamespace(ensure_user=Mock()),
            store=store,
            entitlements=SimpleNamespace(is_super_admin=lambda _user_id: False),
        )

        with patch("poker_bot.handlers.get_services", return_value=services):
            await stats_cmd(update, SimpleNamespace(args=["@bob"]))

        store.build_global_player_stats.assert_not_called()
        store.build_user_player_stats.assert_called_once()

    async def test_group_vs_command_compares_two_explicit_players(self) -> None:
        message = SimpleNamespace(reply_text=AsyncMock(), message_id=77)
        bot = SimpleNamespace(set_message_reaction=AsyncMock(), send_message=AsyncMock())
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=42, username="anna", first_name="Anna"),
            effective_chat=SimpleNamespace(id=-100, type="supergroup", username="poker_club"),
            effective_message=message,
        )
        vs_entry = VsStatsEntry(
            games_played=2,
            first=VsPlayerStats("@anna", Decimal("200"), Decimal("220"), Decimal("20"), Decimal("10")),
            second=VsPlayerStats("@bob", Decimal("200"), Decimal("180"), Decimal("-20"), Decimal("-10")),
        )
        store = SimpleNamespace(
            build_chat_player_stats=Mock(return_value=[]),
            build_chat_vs_stats=Mock(return_value=vs_entry),
        )
        services = SimpleNamespace(
            billing=SimpleNamespace(
                ensure_user=Mock(),
                chat_has_active_subscription=Mock(return_value=True),
            ),
            store=store,
            entitlements=SimpleNamespace(
                is_billing_exempt=lambda _user_id, _chat_id: False,
                is_super_admin=lambda _user_id: False,
            ),
        )

        with patch("poker_bot.handlers.get_services", return_value=services):
            await stats_cmd(update, SimpleNamespace(args=["vs", "@anna", "@bob"], bot=bot))

        store.build_chat_vs_stats.assert_called_once_with(-100, "@anna", "@bob")
        bot.set_message_reaction.assert_awaited_once()
        self.assertEqual(bot.set_message_reaction.await_args.kwargs["chat_id"], -100)
        self.assertEqual(bot.set_message_reaction.await_args.kwargs["message_id"], 77)
        self.assertEqual(bot.set_message_reaction.await_args.kwargs["reaction"][0].emoji, "✈️")
        bot.send_message.assert_awaited_once()
        sent_text = bot.send_message.await_args.kwargs["text"]
        self.assertIn("Общих игр: 2", sent_text)
        self.assertIn("https://t.me/poker_club/77", sent_text)
        message.reply_text.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
