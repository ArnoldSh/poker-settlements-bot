from __future__ import annotations

import importlib.util
import unittest
from types import SimpleNamespace

DEPENDENCIES_AVAILABLE = (
    importlib.util.find_spec("sqlalchemy") is not None
    and importlib.util.find_spec("stripe") is not None
)

if DEPENDENCIES_AVAILABLE:
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from poker_bot.billing import StripeBillingService
    from poker_bot.models import Base, TelegramUserModel, UserSubscriptionModel


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "stripe/sqlalchemy dependencies are not installed in this environment")
class BillingStatusMappingTests(unittest.TestCase):
    def test_active_provider_status_maps_to_active(self) -> None:
        self.assertEqual(StripeBillingService._map_provider_status("active"), "active")

    def test_incomplete_provider_status_maps_to_pending_activation(self) -> None:
        self.assertEqual(
            StripeBillingService._map_provider_status("incomplete"),
            "pending_activation",
        )

    def test_past_due_provider_status_maps_to_past_due(self) -> None:
        self.assertEqual(StripeBillingService._map_provider_status("past_due"), "past_due")

    def test_unpaid_provider_status_maps_to_unpaid(self) -> None:
        self.assertEqual(StripeBillingService._map_provider_status("unpaid"), "unpaid")

    def test_incomplete_expired_maps_to_expired(self) -> None:
        self.assertEqual(
            StripeBillingService._map_provider_status("incomplete_expired"),
            "expired",
        )

    def test_paused_provider_status_maps_to_paused(self) -> None:
        self.assertEqual(StripeBillingService._map_provider_status("paused"), "paused")

    def test_formats_eur_minor_amount(self) -> None:
        self.assertEqual(StripeBillingService._format_amount(499, "eur"), "€4.99")

    def test_formats_unknown_currency_minor_amount(self) -> None:
        self.assertEqual(StripeBillingService._format_amount(1199, "usd"), "11.99 USD")

    def test_deleted_subscription_builds_user_and_admin_notifications(self) -> None:
        from poker_bot.billing import SubscriptionSnapshot

        service = object.__new__(StripeBillingService)
        previous = SubscriptionSnapshot(
            telegram_user_id=42,
            status="active",
            provider="stripe",
            provider_status="active",
            plan_code="monthly",
            current_period_start=None,
            current_period_end=None,
            checkout_session_id=None,
            stripe_customer_id="cus_123",
            stripe_subscription_id="sub_123",
            requested_chat_id=100,
            pending_since=None,
            cancel_requested_at=None,
            cancel_requested_chat_id=200,
            refund_requested_at=None,
            refund_requested_chat_id=None,
        )
        current = SubscriptionSnapshot(
            telegram_user_id=42,
            status="canceled",
            provider="stripe",
            provider_status="canceled",
            plan_code="monthly",
            current_period_start=None,
            current_period_end=None,
            checkout_session_id=None,
            stripe_customer_id="cus_123",
            stripe_subscription_id="sub_123",
            requested_chat_id=100,
            pending_since=None,
            cancel_requested_at=None,
            cancel_requested_chat_id=200,
            refund_requested_at=None,
            refund_requested_chat_id=None,
        )

        user_notifications, admin_notifications = service._build_subscription_notifications(
            previous,
            current,
            "customer.subscription.deleted",
        )

        self.assertEqual(user_notifications[0].chat_id, 200)
        self.assertEqual(len(admin_notifications), 1)


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "stripe/sqlalchemy dependencies are not installed in this environment")
class BillingSubscriptionWebhookTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(engine)
        self.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
        self.service = StripeBillingService(
            SimpleNamespace(stripe_secret_key=None, stripe_enabled=False),
            self.session_factory,
        )

    @staticmethod
    def _subscription_event(subscription_id: str, status: str) -> dict:
        return {
            "type": "customer.subscription.deleted" if status == "canceled" else "customer.subscription.updated",
            "data": {
                "object": {
                    "id": subscription_id,
                    "customer": "cus_123",
                    "status": status,
                    "metadata": {"telegram_user_id": "42"},
                    "items": {"data": []},
                }
            },
        }

    def _seed_subscription(self, subscription_id: str, status: str) -> None:
        with self.session_factory.begin() as session:
            session.add(TelegramUserModel(telegram_user_id=42))
            session.add(
                UserSubscriptionModel(
                    telegram_user_id=42,
                    provider="stripe",
                    provider_status=status,
                    stripe_customer_id="cus_123",
                    stripe_subscription_id=subscription_id,
                    status=status,
                    checkout_session_id="cs_current",
                )
            )

    def _stored_subscription(self) -> UserSubscriptionModel:
        with self.session_factory() as session:
            return session.scalar(
                select(UserSubscriptionModel).where(UserSubscriptionModel.telegram_user_id == 42)
            )

    def test_old_deleted_webhook_does_not_overwrite_active_subscription(self) -> None:
        self._seed_subscription("sub_current", "active")

        with self.session_factory.begin() as session:
            notifications = self.service._handle_event(
                session,
                self._subscription_event("sub_old", "canceled"),
            )

        stored = self._stored_subscription()
        self.assertEqual(stored.stripe_subscription_id, "sub_current")
        self.assertEqual(stored.status, "active")
        self.assertEqual(notifications, ([], []))

    def test_matching_deleted_webhook_updates_current_subscription(self) -> None:
        self._seed_subscription("sub_current", "active")

        with self.session_factory.begin() as session:
            self.service._handle_event(
                session,
                self._subscription_event("sub_current", "canceled"),
            )

        stored = self._stored_subscription()
        self.assertEqual(stored.stripe_subscription_id, "sub_current")
        self.assertEqual(stored.status, "canceled")

    def test_active_webhook_can_recover_terminal_subscription_row(self) -> None:
        self._seed_subscription("sub_old", "canceled")

        with self.session_factory.begin() as session:
            self.service._handle_event(
                session,
                self._subscription_event("sub_current", "active"),
            )

        stored = self._stored_subscription()
        self.assertEqual(stored.stripe_subscription_id, "sub_current")
        self.assertEqual(stored.status, "active")

    def test_old_checkout_webhook_does_not_switch_current_subscription(self) -> None:
        self._seed_subscription("sub_current", "active")
        event = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_old",
                    "customer": "cus_123",
                    "subscription": "sub_old",
                    "client_reference_id": "42",
                    "metadata": {},
                }
            },
        }

        with self.session_factory.begin() as session:
            notifications = self.service._handle_event(session, event)

        stored = self._stored_subscription()
        self.assertEqual(stored.stripe_subscription_id, "sub_current")
        self.assertEqual(stored.status, "active")
        self.assertEqual(notifications, ([], []))


if __name__ == "__main__":
    unittest.main()
