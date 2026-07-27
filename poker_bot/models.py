from __future__ import annotations

from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class TelegramUserModel(Base):
    __tablename__ = "telegram_users"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(sa.BigInteger(), unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    subscription: Mapped["UserSubscriptionModel | None"] = relationship(back_populates="user", uselist=False)


class ChatAdminPermissionModel(Base):
    __tablename__ = "chat_admin_permissions"
    __table_args__ = (
        UniqueConstraint("telegram_user_id", "chat_id", name="uq_chat_admin_permission_user_chat"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    chat_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean(), default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SubscriptionPlanModel(Base):
    __tablename__ = "subscription_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    alias: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    billing_period: Mapped[str] = mapped_column(String(32), index=True)
    stripe_price_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    amount_minor: Mapped[int | None] = mapped_column(nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean(), default=True, index=True)
    licensed_chats_limit: Mapped[int] = mapped_column(default=1)
    closed_games_30d_limit: Mapped[int] = mapped_column(default=50)
    unique_players_30d_limit: Mapped[int] = mapped_column(default=30)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class LimitBoostProductModel(Base):
    __tablename__ = "limit_boost_products"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    alias: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    duration_days: Mapped[int] = mapped_column()
    multiplier: Mapped[float] = mapped_column(Numeric(5, 2), default=2)
    stripe_price_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    amount_minor: Mapped[int | None] = mapped_column(nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean(), default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ChatLimitBoostModel(Base):
    __tablename__ = "chat_limit_boosts"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    owner_telegram_user_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    provider: Mapped[str] = mapped_column(String(32), default="stripe")
    provider_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    checkout_session_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    payment_intent_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stripe_price_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    boost_code: Mapped[str] = mapped_column(String(64), index=True)
    duration_days: Mapped[int] = mapped_column()
    multiplier: Mapped[float] = mapped_column(Numeric(5, 2), default=2)
    extra_closed_games_30d_limit: Mapped[int] = mapped_column()
    extra_unique_players_30d_limit: Mapped[int] = mapped_column()
    status: Mapped[str] = mapped_column(String(64), default="pending", index=True)
    purchased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ChatGameModel(Base):
    __tablename__ = "chat_games"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    status: Mapped[str] = mapped_column(String(32), default="open", index=True)
    input_mode: Mapped[str] = mapped_column(String(32), default="manual", index=True)
    interactive_phase: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_by_telegram_user_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    finalized_by_telegram_user_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fee_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    fee_value: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    fee_owner_telegram_user_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    fee_dealer_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    players: Mapped[list["GamePlayerModel"]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="GamePlayerModel.id",
    )
    interactive_messages: Mapped[list["InteractiveGameMessageModel"]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="InteractiveGameMessageModel.id",
    )
    buyin_entries: Mapped[list["GameBuyinEntryModel"]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="GameBuyinEntryModel.id",
    )


class GamePlayerModel(Base):
    __tablename__ = "game_players"
    __table_args__ = (UniqueConstraint("game_id", "player_name", name="uq_game_player_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("chat_games.id", ondelete="CASCADE"), index=True)
    player_name: Mapped[str] = mapped_column(String(255))
    buyin: Mapped[float] = mapped_column(Numeric(12, 2))
    out: Mapped[float] = mapped_column(Numeric(12, 2))

    game: Mapped[ChatGameModel] = relationship(back_populates="players")


class InteractiveGameMessageModel(Base):
    __tablename__ = "interactive_game_messages"
    __table_args__ = (UniqueConstraint("game_id", "telegram_message_id", name="uq_interactive_game_message"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("chat_games.id", ondelete="CASCADE"), index=True)
    chat_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    telegram_message_id: Mapped[int] = mapped_column(sa.BigInteger())
    telegram_user_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    player_name: Mapped[str] = mapped_column(String(255))
    phase: Mapped[str] = mapped_column(String(32))
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    raw_text: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    game: Mapped[ChatGameModel] = relationship(back_populates="interactive_messages")


class GameBuyinEntryModel(Base):
    __tablename__ = "game_buyin_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("chat_games.id", ondelete="CASCADE"), index=True)
    player_name: Mapped[str] = mapped_column(String(255), index=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    source: Mapped[str] = mapped_column(String(32), default="manual")
    source_message_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    raw_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    game: Mapped[ChatGameModel] = relationship(back_populates="buyin_entries")


class UserSubscriptionModel(Base):
    __tablename__ = "user_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(sa.BigInteger(), ForeignKey("telegram_users.telegram_user_id"), unique=True, index=True)
    provider: Mapped[str] = mapped_column(String(32), default="stripe")
    provider_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    stripe_price_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    plan_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    checkout_session_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="inactive")
    requested_chat_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    pending_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_pending_reminder_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_requested_by_telegram_user_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    cancel_requested_chat_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    refund_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    refund_requested_by_telegram_user_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    refund_requested_chat_id: Mapped[int | None] = mapped_column(sa.BigInteger(), nullable=True)
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped[TelegramUserModel] = relationship(back_populates="subscription")


class ChatFeeSettingModel(Base):
    __tablename__ = "chat_fee_settings"
    __table_args__ = (
        UniqueConstraint("chat_id", "owner_telegram_user_id", name="uq_chat_fee_setting_chat_owner"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    owner_telegram_user_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    fee_type: Mapped[str] = mapped_column(String(16))
    fee_value: Mapped[float] = mapped_column(Numeric(12, 2))
    dealer_name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class StripeEventModel(Base):
    __tablename__ = "stripe_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    event_type: Mapped[str] = mapped_column(String(255))
    object_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    object_reference_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    processing_status: Mapped[str] = mapped_column(String(64), default="processed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavedGroupModel(Base):
    __tablename__ = "saved_groups"
    __table_args__ = (UniqueConstraint("owner_telegram_user_id", "name", name="uq_saved_group_owner_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_telegram_user_id: Mapped[int] = mapped_column(sa.BigInteger(), index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    members: Mapped[list["SavedGroupMemberModel"]] = relationship(
        back_populates="group",
        cascade="all, delete-orphan",
        order_by="SavedGroupMemberModel.id",
    )


class SavedGroupMemberModel(Base):
    __tablename__ = "saved_group_members"
    __table_args__ = (UniqueConstraint("group_id", "player_name", name="uq_saved_group_member_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("saved_groups.id", ondelete="CASCADE"), index=True)
    player_name: Mapped[str] = mapped_column(String(255))

    group: Mapped[SavedGroupModel] = relationship(back_populates="members")


class ProductMetricEventModel(Base):
    __tablename__ = "product_metric_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_name: Mapped[str] = mapped_column(String(128), index=True)
    telegram_user_id: Mapped[int | None] = mapped_column(sa.BigInteger(), index=True, nullable=True)
    chat_id: Mapped[int | None] = mapped_column(sa.BigInteger(), index=True, nullable=True)
    game_id: Mapped[int | None] = mapped_column(ForeignKey("chat_games.id", ondelete="SET NULL"), nullable=True)
    properties_json: Mapped[dict[str, object] | None] = mapped_column(JSON(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

