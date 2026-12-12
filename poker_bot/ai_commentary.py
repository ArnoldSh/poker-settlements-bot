from __future__ import annotations

import json
import logging
from decimal import Decimal
from typing import Any

import httpx
from telegram import Bot

from poker_bot.domain import FeeBreakdown, Transfer
from poker_bot.store import GameSession, PlayerStatsEntry

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """Ты дружелюбный спортивный комментатор домашних покерных игр.
Пиши короткий разбор на русском языке: 2–4 небольших абзаца, максимум 700
символов. Допускаются эмодзи и лёгкий добрый юмор в стиле дружеского чата.
Не оскорбляй игроков, не утверждай, что случайный результат доказывает
мастерство, и не давай финансовых советов.

Все суммы и числа бери только из JSON. Не пересчитывай и не исправляй их.
Если исторических данных мало, прямо скажи об этом. Не используй Markdown,
HTML или кодовые блоки: ответ будет отправлен в Telegram как обычный текст.
"""


def _number(value: Decimal | int | float | None) -> str | int | float | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value.quantize(Decimal("0.01")))
    return value


def _player_payload(session: GameSession, stats: list[PlayerStatsEntry]) -> list[dict[str, Any]]:
    stats_by_name = {entry.player_name.casefold(): entry for entry in stats}
    result: list[dict[str, Any]] = []
    for player in session.game.players.values():
        entry = stats_by_name.get(player.name.casefold())
        current_net = player.net
        historical_games = max(0, (entry.games_played - 1) if entry else 0)
        historical_total_net = (entry.total_net - current_net) if entry else Decimal("0.00")
        historical_average = historical_total_net / historical_games if historical_games else None
        result.append(
            {
                "name": player.name,
                "current": {
                    "buy_in": _number(player.buyin),
                    "out": _number(player.out),
                    "net": _number(current_net),
                },
                "history_before_this_game": {
                    "games": historical_games,
                    "total_net": _number(historical_total_net),
                    "average_net": _number(historical_average),
                    "wins": max(0, entry.wins - (1 if current_net > 0 else 0)) if entry else 0,
                    "losses": max(0, entry.losses - (1 if current_net < 0 else 0)) if entry else 0,
                    "roi_percent": _number(entry.roi_percent) if entry else None,
                    "current_streak": entry.current_streak if entry else 0,
                },
            }
        )
    return result


def build_game_payload(
    session: GameSession,
    stats: list[PlayerStatsEntry],
    transfers: list[Transfer],
    fee: FeeBreakdown | None,
) -> dict[str, Any]:
    return {
        "game_id": session.id,
        "player_count": len(session.game.players),
        "total_buy_in": _number(session.game.total_buyin),
        "total_out": _number(session.game.total_out),
        "players": _player_payload(session, stats),
        "transfers": [
            {"from": item.frm, "to": item.to, "amount": _number(item.amount)}
            for item in transfers
        ],
        "fee": (
            {
                "type": fee.fee_type,
                "value_per_player": _number(fee.fee_value),
                "total": _number(fee.total),
                "dealer": fee.dealer_name,
            }
            if fee
            else None
        ),
    }


class AiCommentaryService:
    def __init__(
        self,
        api_key: str | None,
        base_url: str,
        model: str,
        timeout_seconds: float,
        enabled: bool = False,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._enabled = enabled

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def set_enabled(self, value: bool) -> None:
        self._enabled = value

    async def send_for_game(
        self,
        bot: Bot,
        chat_id: int,
        session: GameSession,
        stats: list[PlayerStatsEntry],
        transfers: list[Transfer],
        fee: FeeBreakdown | None,
    ) -> bool:
        if not self.enabled:
            return False
        if not self.configured:
            logger.warning("AI commentary is enabled but AI_API_KEY is not configured")
            return False

        payload = build_game_payload(session, stats, transfers, fee)
        try:
            commentary = await self._request_commentary(payload)
            if not commentary:
                return False
            await bot.send_message(chat_id=chat_id, text=f"🎭 Разбор игры\n\n{commentary}")
            return True
        except Exception:
            logger.exception("AI game commentary failed for chat %s, game %s", chat_id, session.id)
            return False

    async def _request_commentary(self, payload: dict[str, Any]) -> str | None:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if "openrouter.ai" in self.base_url:
            headers["HTTP-Referer"] = "https://github.com/ArnoldSh/poker-settlements-bot"
            headers["X-Title"] = "Poker Settlements Bot"
        request = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": "Сделай разбор этой игры и сравни результаты с историей игроков:\n"
                    + json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                },
            ],
            "temperature": 0.8,
            "max_tokens": 300,
        }
        timeout = httpx.Timeout(self.timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(self.base_url, headers=headers, json=request)
            response.raise_for_status()
            data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content")
        if not isinstance(content, str):
            return None
        return content.strip()[:1200] or None
