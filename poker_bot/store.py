from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from poker_bot.domain import Game
from poker_bot.models import (
    ChatAdminPermissionModel,
    ChatFeeSettingModel,
    ChatGameModel,
    ChatLimitBoostModel,
    GameBuyinEntryModel,
    GamePlayerModel,
    InteractiveGameMessageModel,
    ProductMetricEventModel,
    SavedGroupMemberModel,
    SavedGroupModel,
    UserSubscriptionModel,
)


@dataclass
class GameSession:
    id: int
    chat_id: int
    status: str
    input_mode: str
    interactive_phase: str | None
    game: Game
    created_by_telegram_user_id: int | None = None
    finalized_by_telegram_user_id: int | None = None
    finalized_at: datetime | None = None
    created_at: datetime | None = None
    fee_type: str | None = None
    fee_value: Decimal | None = None
    fee_owner_telegram_user_id: int | None = None
    fee_dealer_name: str | None = None

    @property
    def is_open(self) -> bool:
        return self.status == "open"

    @property
    def is_closed(self) -> bool:
        return self.status == "closed"

    @property
    def is_interactive(self) -> bool:
        return self.input_mode == "interactive"


@dataclass(frozen=True)
class SavedGroupSnapshot:
    id: int
    owner_telegram_user_id: int
    name: str
    player_names: list[str]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class GameHistoryEntry:
    id: int
    created_at: datetime
    finalized_at: datetime | None
    player_count: int
    total_pot: Decimal
    players: list[str]


@dataclass(frozen=True)
class PlayerStatsEntry:
    player_name: str
    games_played: int
    total_net: Decimal
    average_net: Decimal
    wins: int
    losses: int
    total_buyin: Decimal = Decimal("0.00")
    average_buyin: Decimal = Decimal("0.00")
    average_out: Decimal = Decimal("0.00")
    buyin_entries: int = 0
    rebuys: int = 0
    games_with_rebuys: int = 0
    common_buyins: tuple[Decimal, ...] = ()
    average_duration_minutes: int | None = None
    duration_games_count: int = 0
    last_played_at: datetime | None = None
    draws: int = 0
    median_net: Decimal = Decimal("0.00")
    max_win: Decimal = Decimal("0.00")
    max_loss: Decimal = Decimal("0.00")
    total_wins: Decimal = Decimal("0.00")
    total_losses: Decimal = Decimal("0.00")
    roi_percent: Decimal | None = None
    profit_factor: Decimal | None = None
    total_out: Decimal = Decimal("0.00")
    min_buyin: Decimal = Decimal("0.00")
    max_buyin: Decimal = Decimal("0.00")
    average_single_buyin: Decimal = Decimal("0.00")
    max_single_buyin: Decimal = Decimal("0.00")
    first_played_at: datetime | None = None
    first_win_at: datetime | None = None
    first_win_amount: Decimal | None = None
    last_win_at: datetime | None = None
    last_win_amount: Decimal | None = None
    first_loss_at: datetime | None = None
    first_loss_amount: Decimal | None = None
    last_loss_at: datetime | None = None
    last_loss_amount: Decimal | None = None
    last_game_amount: Decimal | None = None
    current_streak_kind: str | None = None
    current_streak: int = 0
    max_win_streak: int = 0
    max_loss_streak: int = 0
    min_duration_minutes: int | None = None
    max_duration_minutes: int | None = None
    average_game_pot: Decimal = Decimal("0.00")
    max_game_pot: Decimal = Decimal("0.00")
    frequent_players: tuple[tuple[str, int], ...] = ()
    game_dates: tuple[datetime, ...] = ()


@dataclass(frozen=True)
class VsPlayerStats:
    player_name: str
    total_buyin: Decimal
    total_out: Decimal
    total_net: Decimal
    average_net: Decimal


@dataclass(frozen=True)
class VsStatsEntry:
    games_played: int
    first: VsPlayerStats
    second: VsPlayerStats


@dataclass(frozen=True)
class ChatFeeSetting:
    chat_id: int
    owner_telegram_user_id: int
    fee_type: str
    fee_value: Decimal
    dealer_name: str


@dataclass(frozen=True)
class GameAmountEntry:
    player_name: str
    phase: str
    amount: Decimal
    source: str
    raw_text: str | None = None


class DatabaseStore:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    def get_latest(self, chat_id: int) -> GameSession | None:
        with self.session_factory() as session:
            game_row = session.scalar(
                select(ChatGameModel)
                .where(ChatGameModel.chat_id == chat_id, ChatGameModel.status != "invalid")
                .order_by(ChatGameModel.id.desc())
            )
            if game_row is None:
                return None
            return self._to_session(game_row)

    def get_latest_closed(self, chat_id: int) -> GameSession | None:
        with self.session_factory() as session:
            game_row = session.scalar(
                select(ChatGameModel)
                .where(ChatGameModel.chat_id == chat_id, ChatGameModel.status == "closed")
                .order_by(ChatGameModel.id.desc())
            )
            if game_row is None:
                return None
            return self._to_session(game_row)

    def start_new_game(
        self,
        chat_id: int,
        created_by_telegram_user_id: int | None = None,
        player_names: list[str] | None = None,
        input_mode: str = "manual",
        fee_setting: ChatFeeSetting | None = None,
    ) -> GameSession:
        with self.session_factory.begin() as session:
            session.execute(
                delete(ChatGameModel).where(
                    ChatGameModel.chat_id == chat_id,
                    ChatGameModel.status == "open",
                )
            )
            game_row = ChatGameModel(
                chat_id=chat_id,
                status="open",
                input_mode=input_mode,
                interactive_phase="buyin" if input_mode == "interactive" else None,
                created_by_telegram_user_id=created_by_telegram_user_id,
                fee_type=fee_setting.fee_type if fee_setting else None,
                fee_value=float(fee_setting.fee_value) if fee_setting else None,
                fee_owner_telegram_user_id=fee_setting.owner_telegram_user_id if fee_setting else None,
                fee_dealer_name=fee_setting.dealer_name if fee_setting else None,
            )
            session.add(game_row)
            session.flush()

            for player_name in player_names or []:
                game_row.players.append(
                    GamePlayerModel(
                        player_name=player_name,
                        buyin=0,
                        out=0,
                    )
                )

            session.flush()
            session.refresh(game_row)
            return self._to_session(game_row)

    def save_players(self, session_id: int, game: Game) -> None:
        with self.session_factory.begin() as session:
            game_row = session.get(ChatGameModel, session_id)
            if game_row is None:
                raise ValueError("Game session not found.")

            game_row.players.clear()
            session.flush()

            for player in game.players.values():
                game_row.players.append(
                    GamePlayerModel(
                        player_name=player.name,
                        buyin=float(player.buyin),
                        out=float(player.out),
                    )
                )

    def save_interactive_message(
        self,
        session_id: int,
        chat_id: int,
        telegram_message_id: int,
        telegram_user_id: int | None,
        player_name: str,
        phase: str,
        amount: Decimal,
        raw_text: str,
    ) -> GameSession | None:
        with self.session_factory.begin() as session:
            game_row = session.get(ChatGameModel, session_id)
            if game_row is None or game_row.status != "open" or game_row.input_mode != "interactive":
                return None

            if phase == "out":
                message_row = session.scalar(
                    select(InteractiveGameMessageModel).where(
                        InteractiveGameMessageModel.game_id == session_id,
                        InteractiveGameMessageModel.player_name == player_name,
                        InteractiveGameMessageModel.phase == "out",
                    )
                )
            else:
                message_row = session.scalar(
                    select(InteractiveGameMessageModel).where(
                        InteractiveGameMessageModel.game_id == session_id,
                        InteractiveGameMessageModel.telegram_message_id == telegram_message_id,
                    )
                )
            if message_row is None:
                message_row = InteractiveGameMessageModel(
                    game_id=session_id,
                    chat_id=chat_id,
                    telegram_message_id=telegram_message_id,
                    telegram_user_id=telegram_user_id,
                    player_name=player_name,
                    phase=phase,
                    amount=float(amount),
                    raw_text=raw_text[:255],
                )
                session.add(message_row)
            else:
                message_row.telegram_message_id = telegram_message_id
                message_row.telegram_user_id = telegram_user_id
                message_row.player_name = player_name
                message_row.phase = phase
                message_row.amount = float(amount)
                message_row.raw_text = raw_text[:255]

            self._rebuild_interactive_players(session, game_row)
            session.flush()
            session.refresh(game_row)
            return self._to_session(game_row)

    def get_chat_fee_setting(self, chat_id: int, owner_telegram_user_id: int) -> ChatFeeSetting | None:
        with self.session_factory() as session:
            row = session.scalar(
                select(ChatFeeSettingModel).where(
                    ChatFeeSettingModel.chat_id == chat_id,
                    ChatFeeSettingModel.owner_telegram_user_id == owner_telegram_user_id,
                )
            )
            if row is None:
                return None
            return self._to_fee_setting(row)

    def list_chat_fee_settings(self, chat_id: int) -> list[ChatFeeSetting]:
        with self.session_factory() as session:
            rows = session.scalars(
                select(ChatFeeSettingModel)
                .where(ChatFeeSettingModel.chat_id == chat_id)
                .order_by(ChatFeeSettingModel.dealer_name.asc())
            ).all()
            return [self._to_fee_setting(row) for row in rows]

    def set_chat_fee_setting(
        self,
        chat_id: int,
        owner_telegram_user_id: int,
        fee_type: str,
        fee_value: Decimal,
        dealer_name: str,
    ) -> ChatFeeSetting:
        if fee_type != "fixed_per_player":
            raise ValueError("Unsupported fee type.")
        if fee_value <= 0:
            raise ValueError("Fee must be greater than zero.")
        with self.session_factory.begin() as session:
            row = session.scalar(
                select(ChatFeeSettingModel).where(
                    ChatFeeSettingModel.chat_id == chat_id,
                    ChatFeeSettingModel.owner_telegram_user_id == owner_telegram_user_id,
                )
            )
            if row is None:
                row = ChatFeeSettingModel(chat_id=chat_id)
                session.add(row)
            row.owner_telegram_user_id = owner_telegram_user_id
            row.fee_type = fee_type
            row.fee_value = float(fee_value)
            row.dealer_name = dealer_name
            session.flush()
            return self._to_fee_setting(row)

    def clear_chat_fee_setting(self, chat_id: int, owner_telegram_user_id: int) -> None:
        with self.session_factory.begin() as session:
            session.execute(
                delete(ChatFeeSettingModel).where(
                    ChatFeeSettingModel.chat_id == chat_id,
                    ChatFeeSettingModel.owner_telegram_user_id == owner_telegram_user_id,
                )
            )

    def save_players_and_manual_buyins(
        self,
        session_id: int,
        game: Game,
        buyins_by_player: dict[str, list[Decimal]],
        source_message_id: int | None = None,
        raw_text_by_player: dict[str, str] | None = None,
    ) -> None:
        raw_text_by_player = raw_text_by_player or {}
        with self.session_factory.begin() as session:
            game_row = session.get(ChatGameModel, session_id)
            if game_row is None:
                raise ValueError("Game session not found.")

            game_row.players.clear()
            session.flush()

            for player in game.players.values():
                game_row.players.append(
                    GamePlayerModel(
                        player_name=player.name,
                        buyin=float(player.buyin),
                        out=float(player.out),
                    )
                )

            for player_name, buyins in buyins_by_player.items():
                session.execute(
                    delete(GameBuyinEntryModel).where(
                        GameBuyinEntryModel.game_id == session_id,
                        GameBuyinEntryModel.player_name == player_name,
                        GameBuyinEntryModel.source.in_(["manual", "manual_adjustment"]),
                    )
                )
                session.execute(
                    delete(InteractiveGameMessageModel).where(
                        InteractiveGameMessageModel.game_id == session_id,
                        InteractiveGameMessageModel.player_name == player_name,
                    )
                )
                for amount in buyins:
                    session.add(
                        GameBuyinEntryModel(
                            game_id=session_id,
                            player_name=player_name,
                            amount=float(amount),
                            source="manual_adjustment" if amount < 0 else "manual",
                            source_message_id=source_message_id,
                            raw_text=raw_text_by_player.get(player_name, "")[:255],
                        )
                    )

    def save_players_and_add_manual_buyin(
        self,
        session_id: int,
        game: Game,
        player_name: str,
        amount: Decimal,
        source_message_id: int | None = None,
        raw_text: str | None = None,
    ) -> None:
        with self.session_factory.begin() as session:
            game_row = session.get(ChatGameModel, session_id)
            if game_row is None:
                raise ValueError("Game session not found.")

            game_row.players.clear()
            session.flush()

            for player in game.players.values():
                game_row.players.append(
                    GamePlayerModel(
                        player_name=player.name,
                        buyin=float(player.buyin),
                        out=float(player.out),
                    )
                )

            session.add(
                GameBuyinEntryModel(
                    game_id=session_id,
                    player_name=player_name,
                    amount=float(amount),
                    source="manual_adjustment" if amount < 0 else "manual",
                    source_message_id=source_message_id,
                    raw_text=(raw_text or "")[:255],
                )
            )

    def delete_manual_buyins_for_player(self, session_id: int, player_name: str) -> None:
        with self.session_factory.begin() as session:
            session.execute(
                delete(GameBuyinEntryModel).where(
                    GameBuyinEntryModel.game_id == session_id,
                    GameBuyinEntryModel.player_name == player_name,
                    GameBuyinEntryModel.source.in_(["manual", "manual_adjustment"]),
                )
            )
            session.execute(
                delete(InteractiveGameMessageModel).where(
                    InteractiveGameMessageModel.game_id == session_id,
                    InteractiveGameMessageModel.player_name == player_name,
                )
            )

    def delete_manual_buyins_for_game(self, session_id: int) -> None:
        with self.session_factory.begin() as session:
            session.execute(
                delete(GameBuyinEntryModel).where(
                    GameBuyinEntryModel.game_id == session_id,
                    GameBuyinEntryModel.source.in_(["manual", "manual_adjustment"]),
                )
            )
            session.execute(
                delete(InteractiveGameMessageModel).where(
                    InteractiveGameMessageModel.game_id == session_id,
                )
            )

    def finish_interactive_buyins(self, session_id: int) -> GameSession:
        with self.session_factory.begin() as session:
            game_row = session.get(ChatGameModel, session_id)
            if game_row is None:
                raise ValueError("Game session not found.")
            if game_row.input_mode != "interactive":
                raise ValueError("This game is not in interactive mode.")
            if game_row.interactive_phase != "buyin":
                raise ValueError("Interactive buy-ins are already finished.")

            game_row.interactive_phase = "out"
            session.flush()
            session.refresh(game_row)
            return self._to_session(game_row)

    def restart_interactive_flow(self, session_id: int) -> GameSession:
        with self.session_factory.begin() as session:
            game_row = session.get(ChatGameModel, session_id)
            if game_row is None:
                raise ValueError("Game session not found.")
            if game_row.input_mode != "interactive":
                raise ValueError("This game is not in interactive mode.")

            self._rebuild_interactive_players(session, game_row)
            session.flush()
            session.refresh(game_row)
            return self._to_session(game_row)

    def complete_game(self, session_id: int, finalized_by_telegram_user_id: int | None) -> GameSession:
        with self.session_factory.begin() as session:
            game_row = session.get(ChatGameModel, session_id)
            if game_row is None:
                raise ValueError("Game session not found.")

            game_row.status = "closed"
            game_row.finalized_by_telegram_user_id = finalized_by_telegram_user_id
            game_row.finalized_at = datetime.now(timezone.utc)
            session.flush()
            session.refresh(game_row)
            return self._to_session(game_row)

    def mark_game_invalid(self, chat_id: int, game_id: int) -> GameSession | None:
        with self.session_factory.begin() as session:
            game_row = session.scalar(
                select(ChatGameModel).where(
                    ChatGameModel.id == game_id,
                    ChatGameModel.chat_id == chat_id,
                )
            )
            if game_row is None:
                return None
            game_row.status = "invalid"
            game_row.interactive_phase = None
            session.flush()
            session.refresh(game_row)
            return self._to_session(game_row)

    def count_trial_games_for_chat(self, chat_id: int, trial_period_end: datetime) -> int:
        with self.session_factory() as session:
            first_game_at = session.scalar(
                select(func.min(ChatGameModel.created_at)).where(ChatGameModel.chat_id == chat_id)
            )
            if first_game_at is None:
                return 0
            return int(
                session.scalar(
                    select(func.count(ChatGameModel.id)).where(
                        ChatGameModel.chat_id == chat_id,
                        ChatGameModel.created_at >= first_game_at,
                        ChatGameModel.created_at < trial_period_end,
                    )
                )
                or 0
            )

    def first_game_started_at_for_chat(self, chat_id: int) -> datetime | None:
        with self.session_factory() as session:
            return session.scalar(
                select(func.min(ChatGameModel.created_at)).where(ChatGameModel.chat_id == chat_id)
            )

    def count_closed_games_for_chat_since(self, chat_id: int, since: datetime) -> int:
        with self.session_factory() as session:
            closed_at = func.coalesce(ChatGameModel.finalized_at, ChatGameModel.updated_at, ChatGameModel.created_at)
            return int(
                session.scalar(
                    select(func.count(ChatGameModel.id)).where(
                        ChatGameModel.chat_id == chat_id,
                        ChatGameModel.status == "closed",
                        closed_at >= since,
                    )
                )
                or 0
            )

    def count_unique_players_for_chat_since(self, chat_id: int, since: datetime) -> int:
        with self.session_factory() as session:
            closed_at = func.coalesce(ChatGameModel.finalized_at, ChatGameModel.updated_at, ChatGameModel.created_at)
            return int(
                session.scalar(
                    select(func.count(func.distinct(GamePlayerModel.player_name)))
                    .join(ChatGameModel, GamePlayerModel.game_id == ChatGameModel.id)
                    .where(
                        ChatGameModel.chat_id == chat_id,
                        ChatGameModel.status == "closed",
                        closed_at >= since,
                    )
                )
                or 0
            )

    def save_group(
        self,
        owner_telegram_user_id: int,
        name: str,
        player_names: list[str],
    ) -> SavedGroupSnapshot:
        with self.session_factory.begin() as session:
            group_row = session.scalar(
                select(SavedGroupModel).where(
                    SavedGroupModel.owner_telegram_user_id == owner_telegram_user_id,
                    SavedGroupModel.name == name,
                )
            )
            if group_row is None:
                group_row = SavedGroupModel(
                    owner_telegram_user_id=owner_telegram_user_id,
                    name=name,
                )
                session.add(group_row)
                session.flush()

            group_row.members.clear()
            session.flush()

            for player_name in player_names:
                group_row.members.append(SavedGroupMemberModel(player_name=player_name))

            session.flush()
            session.refresh(group_row)
            return self._to_saved_group_snapshot(group_row)

    def get_saved_group(self, owner_telegram_user_id: int, name: str) -> SavedGroupSnapshot | None:
        with self.session_factory() as session:
            group_row = session.scalar(
                select(SavedGroupModel).where(
                    SavedGroupModel.owner_telegram_user_id == owner_telegram_user_id,
                    SavedGroupModel.name == name,
                )
            )
            if group_row is None:
                return None
            return self._to_saved_group_snapshot(group_row)

    def list_saved_groups(self, owner_telegram_user_id: int) -> list[SavedGroupSnapshot]:
        with self.session_factory() as session:
            rows = session.scalars(
                select(SavedGroupModel)
                .where(SavedGroupModel.owner_telegram_user_id == owner_telegram_user_id)
                .order_by(SavedGroupModel.name.asc())
            ).all()
            return [self._to_saved_group_snapshot(row) for row in rows]

    def list_closed_games(self, chat_id: int, limit: int = 10) -> list[GameHistoryEntry]:
        with self.session_factory() as session:
            rows = session.scalars(
                select(ChatGameModel)
                .where(ChatGameModel.chat_id == chat_id, ChatGameModel.status == "closed")
                .order_by(ChatGameModel.id.desc())
                .limit(limit)
            ).all()
            return [self._to_history_entry(row) for row in rows]

    def list_known_group_chat_ids(self) -> list[int]:
        with self.session_factory() as session:
            chat_ids: set[int] = set()
            chat_id_queries = [
                select(ChatGameModel.chat_id).distinct(),
                select(InteractiveGameMessageModel.chat_id).distinct(),
                # Deprecated ACL rows still help discover historical group chats;
                # they no longer grant any runtime permissions.
                select(ChatAdminPermissionModel.chat_id).distinct(),
                select(ChatLimitBoostModel.chat_id).distinct(),
                select(ProductMetricEventModel.chat_id).where(ProductMetricEventModel.chat_id.is_not(None)).distinct(),
                select(UserSubscriptionModel.requested_chat_id)
                .where(UserSubscriptionModel.requested_chat_id.is_not(None))
                .distinct(),
                select(UserSubscriptionModel.cancel_requested_chat_id)
                .where(UserSubscriptionModel.cancel_requested_chat_id.is_not(None))
                .distinct(),
                select(UserSubscriptionModel.refund_requested_chat_id)
                .where(UserSubscriptionModel.refund_requested_chat_id.is_not(None))
                .distinct(),
            ]
            for query in chat_id_queries:
                for chat_id in session.scalars(query):
                    if chat_id is not None and int(chat_id) < 0:
                        chat_ids.add(int(chat_id))
            return sorted(chat_ids)

    def build_chat_player_stats(self, chat_id: int) -> list[PlayerStatsEntry]:
        return self._build_player_stats(chat_ids={chat_id})

    def build_user_player_stats(
        self,
        telegram_user_id: int,
        player_aliases: list[str],
        chat_ids: set[int],
        display_name: str,
    ) -> list[PlayerStatsEntry]:
        if not chat_ids:
            return []

        with self.session_factory() as session:
            identity_rows = session.execute(
                select(
                    InteractiveGameMessageModel.chat_id,
                    InteractiveGameMessageModel.player_name,
                )
                .where(
                    InteractiveGameMessageModel.telegram_user_id == telegram_user_id,
                    InteractiveGameMessageModel.chat_id.in_(chat_ids),
                )
                .distinct()
            )
            player_names_by_chat: dict[int, set[str]] = {}
            for chat_id, player_name in identity_rows:
                player_names_by_chat.setdefault(int(chat_id), set()).add(player_name.lower())

        return self._build_player_stats(
            chat_ids=chat_ids,
            player_names_by_chat=player_names_by_chat,
            fallback_player_names={name.lower() for name in player_aliases},
            aggregate_player_name=display_name,
        )

    def build_global_player_stats(self, player_name: str) -> list[PlayerStatsEntry]:
        """Build one player's stats across every known group chat by Telegram nickname."""
        chat_ids = set(self.list_known_group_chat_ids())
        return self._build_player_stats(
            chat_ids=chat_ids,
            player_names_by_chat={},
            fallback_player_names={player_name.lower()},
            aggregate_player_name=player_name,
        )

    def build_chat_vs_stats(self, chat_id: int, first_name: str, second_name: str) -> VsStatsEntry:
        requested_names = (first_name.lower(), second_name.lower())
        totals = {
            requested_names[0]: {"name": first_name, "buyin": Decimal("0.00"), "out": Decimal("0.00")},
            requested_names[1]: {"name": second_name, "buyin": Decimal("0.00"), "out": Decimal("0.00")},
        }
        games_played = 0

        with self.session_factory() as session:
            rows = session.scalars(
                select(ChatGameModel)
                .where(ChatGameModel.chat_id == chat_id, ChatGameModel.status == "closed")
                .order_by(ChatGameModel.id.asc())
            ).all()
            for game_row in rows:
                players = {player.player_name.lower(): player for player in game_row.players}
                if not all(name in players for name in requested_names):
                    continue
                games_played += 1
                for name in requested_names:
                    player = players[name]
                    totals[name]["name"] = player.player_name
                    totals[name]["buyin"] = Decimal(totals[name]["buyin"]) + Decimal(str(player.buyin))
                    totals[name]["out"] = Decimal(totals[name]["out"]) + Decimal(str(player.out))

        def player_stats(name: str) -> VsPlayerStats:
            total_buyin = Decimal(totals[name]["buyin"]).quantize(Decimal("0.01"))
            total_out = Decimal(totals[name]["out"]).quantize(Decimal("0.01"))
            total_net = (total_out - total_buyin).quantize(Decimal("0.01"))
            average_net = (
                (total_net / games_played).quantize(Decimal("0.01"))
                if games_played
                else Decimal("0.00")
            )
            return VsPlayerStats(
                player_name=str(totals[name]["name"]),
                total_buyin=total_buyin,
                total_out=total_out,
                total_net=total_net,
                average_net=average_net,
            )

        return VsStatsEntry(
            games_played=games_played,
            first=player_stats(requested_names[0]),
            second=player_stats(requested_names[1]),
        )

    def _build_player_stats(
        self,
        chat_ids: set[int],
        player_names_by_chat: dict[int, set[str]] | None = None,
        fallback_player_names: set[str] | None = None,
        aggregate_player_name: str | None = None,
    ) -> list[PlayerStatsEntry]:
        if not chat_ids:
            return []

        with self.session_factory() as session:
            rows = session.scalars(
                select(ChatGameModel)
                .where(ChatGameModel.chat_id.in_(chat_ids), ChatGameModel.status == "closed")
                .order_by(ChatGameModel.id.asc())
            ).all()

            totals: dict[str, dict[str, object]] = {}
            for game_row in rows:
                duration_minutes: int | None = None
                if game_row.finalized_at is not None and game_row.created_at is not None:
                    duration = game_row.finalized_at - game_row.created_at
                    duration_seconds = duration.total_seconds()
                    # Historical imports and old manual backfills were often
                    # created and finalized within zero or one minute. Their real
                    # duration is unknown, so keep the game in all other stats but
                    # do not let that placeholder interval distort time metrics.
                    if duration_seconds >= 120:
                        duration_minutes = int(duration_seconds // 60)

                game_pot = sum(
                    (Decimal(str(row.buyin)) for row in game_row.players),
                    Decimal("0.00"),
                ).quantize(Decimal("0.01"))
                for player_row in game_row.players:
                    stats_player_name = player_row.player_name
                    if player_names_by_chat is not None:
                        player_name_key = player_row.player_name.lower()
                        linked_names = player_names_by_chat.get(game_row.chat_id, set())
                        if player_name_key not in linked_names and player_name_key not in (fallback_player_names or set()):
                            continue
                        stats_player_name = aggregate_player_name or player_row.player_name
                    item = totals.setdefault(
                        stats_player_name,
                        {
                            "games_played": 0,
                            "total_net": Decimal("0.00"),
                            "total_buyin": Decimal("0.00"),
                            "total_out": Decimal("0.00"),
                            "wins": 0,
                            "losses": 0,
                            "buyin_entries": 0,
                            "rebuys": 0,
                            "games_with_rebuys": 0,
                            "duration_games": 0,
                            "total_duration_minutes": 0,
                            "last_played_at": None,
                            "buyin_amounts": Counter(),
                            "net_results": [],
                            "game_buyins": [],
                            "durations": [],
                            "game_pots": [],
                            "frequent_players": Counter(),
                        },
                    )
                    buyin = Decimal(str(player_row.buyin)).quantize(Decimal("0.01"))
                    out = Decimal(str(player_row.out)).quantize(Decimal("0.01"))
                    net = (out - buyin).quantize(Decimal("0.01"))
                    buyin_amounts = [
                        Decimal(str(entry.amount)).quantize(Decimal("0.01"))
                        for entry in game_row.buyin_entries
                        if entry.player_name == player_row.player_name and Decimal(str(entry.amount)) > 0
                    ]
                    buyin_amounts.extend(
                        Decimal(str(message.amount)).quantize(Decimal("0.01"))
                        for message in game_row.interactive_messages
                        if (
                            message.player_name == player_row.player_name
                            and message.phase == "buyin"
                            and Decimal(str(message.amount)) > 0
                        )
                    )
                    if not buyin_amounts and buyin > 0:
                        buyin_amounts = [buyin]
                    buyin_entry_count = len(buyin_amounts)
                    played_at = game_row.finalized_at or game_row.created_at

                    item["games_played"] = int(item["games_played"]) + 1
                    item["total_net"] = Decimal(item["total_net"]) + net
                    item["total_buyin"] = Decimal(item["total_buyin"]) + buyin
                    item["total_out"] = Decimal(item["total_out"]) + out
                    item["net_results"].append((played_at, net))
                    item["game_buyins"].append(buyin)
                    item["game_pots"].append(game_pot)
                    frequent_players = item["frequent_players"]
                    if isinstance(frequent_players, Counter):
                        linked_names = player_names_by_chat.get(game_row.chat_id, set()) if player_names_by_chat else set()
                        own_names = linked_names | (fallback_player_names or set()) | {player_row.player_name.lower()}
                        for other_player in game_row.players:
                            if other_player.player_name.lower() not in own_names:
                                frequent_players[other_player.player_name] += 1
                    item["buyin_entries"] = int(item["buyin_entries"]) + buyin_entry_count
                    item["rebuys"] = int(item["rebuys"]) + max(0, buyin_entry_count - 1)
                    if buyin_entry_count > 1:
                        item["games_with_rebuys"] = int(item["games_with_rebuys"]) + 1
                    for amount in buyin_amounts:
                        counter = item["buyin_amounts"]
                        if isinstance(counter, Counter):
                            counter[amount] += 1
                    if net > 0:
                        item["wins"] = int(item["wins"]) + 1
                    elif net < 0:
                        item["losses"] = int(item["losses"]) + 1
                    if duration_minutes is not None:
                        item["duration_games"] = int(item["duration_games"]) + 1
                        item["total_duration_minutes"] = int(item["total_duration_minutes"]) + duration_minutes
                        item["durations"].append(duration_minutes)
                    last_played_at = item["last_played_at"]
                    if played_at is not None and (last_played_at is None or played_at > last_played_at):
                        item["last_played_at"] = played_at

            results: list[PlayerStatsEntry] = []
            for player_name, item in totals.items():
                games_played = int(item["games_played"])
                total_net = Decimal(item["total_net"]).quantize(Decimal("0.01"))
                total_buyin = Decimal(item["total_buyin"]).quantize(Decimal("0.01"))
                total_out = Decimal(item["total_out"]).quantize(Decimal("0.01"))
                average_net = (total_net / games_played).quantize(Decimal("0.01")) if games_played else Decimal("0.00")
                average_buyin = (total_buyin / games_played).quantize(Decimal("0.01")) if games_played else Decimal("0.00")
                average_out = (total_out / games_played).quantize(Decimal("0.01")) if games_played else Decimal("0.00")
                duration_games = int(item["duration_games"])
                average_duration_minutes = (
                    int(int(item["total_duration_minutes"]) / duration_games)
                    if duration_games
                    else None
                )
                buyin_amounts = item["buyin_amounts"]
                common_buyins = ()
                if isinstance(buyin_amounts, Counter):
                    common_buyins = tuple(amount for amount, _ in buyin_amounts.most_common(3))
                # Games may be imported long after they were played, so database
                # IDs do not necessarily reflect chronology. All first/last and
                # streak metrics must follow the actual game date.
                net_results = sorted(item["net_results"], key=lambda result: result[0])
                nets = [amount for _played_at, amount in net_results]
                sorted_nets = sorted(nets)
                if games_played % 2:
                    median_net = sorted_nets[games_played // 2]
                else:
                    middle = games_played // 2
                    median_net = ((sorted_nets[middle - 1] + sorted_nets[middle]) / 2).quantize(Decimal("0.01"))
                positive_nets = [amount for amount in nets if amount > 0]
                negative_nets = [amount for amount in nets if amount < 0]
                total_wins = sum(positive_nets, Decimal("0.00")).quantize(Decimal("0.01"))
                total_losses = sum(negative_nets, Decimal("0.00")).quantize(Decimal("0.01"))
                roi_percent = (
                    (total_net / total_buyin * 100).quantize(Decimal("0.1"))
                    if total_buyin > 0
                    else None
                )
                profit_factor = (
                    (total_wins / abs(total_losses)).quantize(Decimal("0.01"))
                    if total_losses < 0
                    else None
                )
                game_buyins = item["game_buyins"]
                durations = item["durations"]
                game_pots = item["game_pots"]
                frequent_players = item["frequent_players"]
                sorted_frequent_players = ()
                if isinstance(frequent_players, Counter):
                    sorted_frequent_players = tuple(
                        sorted(
                            frequent_players.items(),
                            key=lambda pair: (-pair[1], pair[0].lower()),
                        )
                    )
                all_buyins = list(buyin_amounts.elements()) if isinstance(buyin_amounts, Counter) else []
                wins_with_dates = [(played_at, amount) for played_at, amount in net_results if amount > 0]
                losses_with_dates = [(played_at, amount) for played_at, amount in net_results if amount < 0]
                current_kind, current_count, max_win_streak, max_loss_streak = self._stats_streaks(nets)
                results.append(
                    PlayerStatsEntry(
                        player_name=player_name,
                        games_played=games_played,
                        total_net=total_net,
                        average_net=average_net,
                        wins=int(item["wins"]),
                        losses=int(item["losses"]),
                        total_buyin=total_buyin,
                        average_buyin=average_buyin,
                        average_out=average_out,
                        buyin_entries=int(item["buyin_entries"]),
                        rebuys=int(item["rebuys"]),
                        games_with_rebuys=int(item["games_with_rebuys"]),
                        common_buyins=common_buyins,
                        average_duration_minutes=average_duration_minutes,
                        duration_games_count=duration_games,
                        last_played_at=net_results[-1][0] if net_results else None,
                        draws=games_played - int(item["wins"]) - int(item["losses"]),
                        median_net=median_net,
                        max_win=max(positive_nets, default=Decimal("0.00")),
                        max_loss=min(negative_nets, default=Decimal("0.00")),
                        total_wins=total_wins,
                        total_losses=total_losses,
                        roi_percent=roi_percent,
                        profit_factor=profit_factor,
                        total_out=total_out,
                        min_buyin=min(game_buyins, default=Decimal("0.00")),
                        max_buyin=max(game_buyins, default=Decimal("0.00")),
                        average_single_buyin=(
                            (total_buyin / int(item["buyin_entries"])).quantize(Decimal("0.01"))
                            if int(item["buyin_entries"]) else Decimal("0.00")
                        ),
                        max_single_buyin=max(all_buyins, default=Decimal("0.00")),
                        first_played_at=net_results[0][0] if net_results else None,
                        first_win_at=wins_with_dates[0][0] if wins_with_dates else None,
                        first_win_amount=wins_with_dates[0][1] if wins_with_dates else None,
                        last_win_at=wins_with_dates[-1][0] if wins_with_dates else None,
                        last_win_amount=wins_with_dates[-1][1] if wins_with_dates else None,
                        first_loss_at=losses_with_dates[0][0] if losses_with_dates else None,
                        first_loss_amount=losses_with_dates[0][1] if losses_with_dates else None,
                        last_loss_at=losses_with_dates[-1][0] if losses_with_dates else None,
                        last_loss_amount=losses_with_dates[-1][1] if losses_with_dates else None,
                        last_game_amount=nets[-1] if nets else None,
                        current_streak_kind=current_kind,
                        current_streak=current_count,
                        max_win_streak=max_win_streak,
                        max_loss_streak=max_loss_streak,
                        min_duration_minutes=min(durations) if durations else None,
                        max_duration_minutes=max(durations) if durations else None,
                        average_game_pot=(
                            (sum(game_pots, Decimal("0.00")) / games_played).quantize(Decimal("0.01"))
                            if games_played else Decimal("0.00")
                        ),
                        max_game_pot=max(game_pots, default=Decimal("0.00")),
                        frequent_players=sorted_frequent_players,
                        game_dates=tuple(played_at for played_at, _amount in net_results),
                    )
                )
            return sorted(results, key=lambda item: (item.total_net, item.average_net, item.player_name), reverse=True)

    @staticmethod
    def _stats_streaks(nets: list[Decimal]) -> tuple[str | None, int, int, int]:
        current_kind: str | None = None
        current_count = 0
        max_win = 0
        max_loss = 0
        for net in nets:
            kind = "win" if net > 0 else ("lose" if net < 0 else None)
            if kind is None:
                current_kind = None
                current_count = 0
                continue
            if kind == current_kind:
                current_count += 1
            else:
                current_kind = kind
                current_count = 1
            if kind == "win":
                max_win = max(max_win, current_count)
            else:
                max_loss = max(max_loss, current_count)
        return current_kind, current_count, max_win, max_loss

    def find_player_name_for_telegram_user(self, chat_id: int, telegram_user_id: int | None) -> str | None:
        if telegram_user_id is None:
            return None
        with self.session_factory() as session:
            return session.scalar(
                select(InteractiveGameMessageModel.player_name)
                .join(ChatGameModel, ChatGameModel.id == InteractiveGameMessageModel.game_id)
                .where(
                    ChatGameModel.chat_id == chat_id,
                    ChatGameModel.status == "closed",
                    InteractiveGameMessageModel.telegram_user_id == telegram_user_id,
                )
                .order_by(ChatGameModel.id.desc(), InteractiveGameMessageModel.id.desc())
                .limit(1)
            )

    def list_game_amount_entries(self, session_id: int) -> list[GameAmountEntry]:
        with self.session_factory() as session:
            game_row = session.get(ChatGameModel, session_id)
            if game_row is None:
                return []

            entries: list[GameAmountEntry] = []
            buyin_players_with_entries: set[str] = set()
            out_players_with_entries: set[str] = set()

            for buyin_entry in game_row.buyin_entries:
                amount = Decimal(str(buyin_entry.amount)).quantize(Decimal("0.01"))
                buyin_players_with_entries.add(buyin_entry.player_name)
                entries.append(
                    GameAmountEntry(
                        player_name=buyin_entry.player_name,
                        phase="buyin",
                        amount=amount,
                        source=buyin_entry.source,
                        raw_text=buyin_entry.raw_text,
                    )
                )

            for message_row in game_row.interactive_messages:
                amount = Decimal(str(message_row.amount)).quantize(Decimal("0.01"))
                if message_row.phase == "buyin":
                    buyin_players_with_entries.add(message_row.player_name)
                elif message_row.phase == "out":
                    out_players_with_entries.add(message_row.player_name)
                entries.append(
                    GameAmountEntry(
                        player_name=message_row.player_name,
                        phase=message_row.phase,
                        amount=amount,
                        source="interactive",
                        raw_text=message_row.raw_text,
                    )
                )

            for player_row in game_row.players:
                buyin = Decimal(str(player_row.buyin)).quantize(Decimal("0.01"))
                out = Decimal(str(player_row.out)).quantize(Decimal("0.01"))
                if buyin != 0 and player_row.player_name not in buyin_players_with_entries:
                    entries.append(
                        GameAmountEntry(
                            player_name=player_row.player_name,
                            phase="buyin",
                            amount=buyin,
                            source="aggregate",
                        )
                    )
                if out != 0 and player_row.player_name not in out_players_with_entries:
                    entries.append(
                        GameAmountEntry(
                            player_name=player_row.player_name,
                            phase="out",
                            amount=out,
                            source="aggregate",
                        )
                    )

            return entries

    def record_product_event(
        self,
        event_name: str,
        telegram_user_id: int | None = None,
        chat_id: int | None = None,
        game_id: int | None = None,
        properties: dict[str, object] | None = None,
    ) -> None:
        with self.session_factory.begin() as session:
            session.add(
                ProductMetricEventModel(
                    event_name=event_name,
                    telegram_user_id=telegram_user_id,
                    chat_id=chat_id,
                    game_id=game_id,
                    properties_json=properties,
                )
            )

    @staticmethod
    def _to_session(game_row: ChatGameModel) -> GameSession:
        game = Game()
        for player_row in game_row.players:
            game.add_or_update(
                player_row.player_name,
                Decimal(str(player_row.buyin)),
                Decimal(str(player_row.out)),
            )
        return GameSession(
            id=game_row.id,
            chat_id=game_row.chat_id,
            status=game_row.status,
            input_mode=game_row.input_mode,
            interactive_phase=game_row.interactive_phase,
            game=game,
            created_by_telegram_user_id=game_row.created_by_telegram_user_id,
            finalized_by_telegram_user_id=game_row.finalized_by_telegram_user_id,
            finalized_at=game_row.finalized_at,
            created_at=game_row.created_at,
            fee_type=game_row.fee_type,
            fee_value=(
                Decimal(str(game_row.fee_value)).quantize(Decimal("0.01"))
                if game_row.fee_value is not None
                else None
            ),
            fee_owner_telegram_user_id=game_row.fee_owner_telegram_user_id,
            fee_dealer_name=game_row.fee_dealer_name,
        )

    @staticmethod
    def _to_fee_setting(row: ChatFeeSettingModel) -> ChatFeeSetting:
        return ChatFeeSetting(
            chat_id=row.chat_id,
            owner_telegram_user_id=row.owner_telegram_user_id,
            fee_type=row.fee_type,
            fee_value=Decimal(str(row.fee_value)).quantize(Decimal("0.01")),
            dealer_name=row.dealer_name,
        )

    @staticmethod
    def _rebuild_interactive_players(session: Session, game_row: ChatGameModel) -> None:
        totals: dict[str, dict[str, Decimal]] = {}
        for message_row in game_row.interactive_messages:
            player_totals = totals.setdefault(
                message_row.player_name,
                {"buyin": Decimal("0.00"), "out": Decimal("0.00")},
            )
            amount = Decimal(str(message_row.amount)).quantize(Decimal("0.01"))
            if message_row.phase == "buyin":
                player_totals["buyin"] += amount
            elif message_row.phase == "out":
                player_totals["out"] += amount

        game_row.players.clear()
        session.flush()
        for player_name, player_totals in totals.items():
            game_row.players.append(
                GamePlayerModel(
                    player_name=player_name,
                    buyin=float(player_totals["buyin"].quantize(Decimal("0.01"))),
                    out=float(player_totals["out"].quantize(Decimal("0.01"))),
                )
            )

    @staticmethod
    def _to_saved_group_snapshot(group_row: SavedGroupModel) -> SavedGroupSnapshot:
        return SavedGroupSnapshot(
            id=group_row.id,
            owner_telegram_user_id=group_row.owner_telegram_user_id,
            name=group_row.name,
            player_names=[member.player_name for member in group_row.members],
            created_at=group_row.created_at,
            updated_at=group_row.updated_at,
        )

    @staticmethod
    def _to_history_entry(game_row: ChatGameModel) -> GameHistoryEntry:
        total_pot = Decimal("0.00")
        players: list[str] = []
        for player_row in game_row.players:
            total_pot += Decimal(str(player_row.buyin))
            players.append(player_row.player_name)
        return GameHistoryEntry(
            id=game_row.id,
            created_at=game_row.created_at,
            finalized_at=game_row.finalized_at,
            player_count=len(players),
            total_pot=total_pot.quantize(Decimal("0.01")),
            players=players,
        )
