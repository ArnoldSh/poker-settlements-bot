from __future__ import annotations

from decimal import Decimal
from html import escape

from poker_bot.domain import FeeBreakdown, Game, Transfer
from poker_bot.formatting import MONEY_Q, eur
from poker_bot.i18n import tr
from poker_bot.store import GameAmountEntry, GameHistoryEntry, PlayerStatsEntry, SavedGroupSnapshot


def render_table(game: Game) -> str:
    if not game.players:
        return tr("list_empty")

    lines = [tr("table_header"), "-" * 30]
    for player in sorted(game.players.values(), key=lambda item: item.name.lower()):
        lines.append(f"{player.name} | {eur(player.buyin)} | {eur(player.out)} | <b>{eur(player.net)}</b>")

    lines.append("-" * 30)
    lines.append(
        tr(
            "table_totals",
            buyin=eur(game.total_buyin),
            out=eur(game.total_out),
            net=eur(game.total_out - game.total_buyin),
        )
    )
    return "\n".join(lines)


def render_balance_analysis(game: Game, entries: list[GameAmountEntry]) -> str:
    diff = (game.total_out - game.total_buyin).quantize(MONEY_Q)
    if diff == 0:
        return tr("list_analysis_balanced")

    gap = abs(diff).quantize(MONEY_Q)
    lines = [tr("list_analysis_title")]
    if diff > 0:
        lines.append(tr("list_analysis_out_over", amount=eur(gap)))
        lines.append(tr("list_analysis_out_over_hint", amount=eur(gap)))
        suspicious_phase = "out"
    else:
        lines.append(tr("list_analysis_buyin_over", amount=eur(gap)))
        lines.append(tr("list_analysis_buyin_over_hint", amount=eur(gap)))
        suspicious_phase = "buyin"

    exact_entries = [
        entry for entry in entries
        if entry.phase == suspicious_phase and entry.amount == gap
    ]
    if exact_entries:
        lines.append(tr("list_analysis_exact_title"))
        for entry in exact_entries[:5]:
            raw = f" ({entry.raw_text})" if entry.raw_text else ""
            lines.append(
                tr(
                    "list_analysis_exact_item",
                    player=entry.player_name,
                    phase=tr(f"list_analysis_phase_{entry.phase}"),
                    amount=eur(entry.amount),
                    raw=raw,
                )
            )

    player_matches = []
    for player in game.players.values():
        if suspicious_phase == "buyin" and player.buyin == gap:
            player_matches.append(tr("list_analysis_player_buyin_match", player=player.name, amount=eur(gap)))
        if suspicious_phase == "out" and player.out == gap:
            player_matches.append(tr("list_analysis_player_out_match", player=player.name, amount=eur(gap)))

    for item in player_matches[:5]:
        if item not in lines:
            lines.append(item)

    if not exact_entries and not player_matches:
        lines.append(tr("list_analysis_no_exact", amount=eur(gap)))

    return "\n".join(lines)


def render_transfers(header: str, highlights: str, game: Game, transfers: list[Transfer]) -> str:
    total = sum((transfer.amount for transfer in transfers), Decimal(0)).quantize(MONEY_Q)
    sorted_players = sorted(game.players.values(), key=lambda item: (item.net, item.name), reverse=True)
    standings = []
    for player in sorted_players:
        marker = "🏆" if player.net > 0 else ("😬" if player.net < 0 else "🤝")
        standings.append(f"{marker} {player.name} {eur(player.net)}")

    transfer_lines = [f"{transfer.frm} -> {transfer.to} {eur(transfer.amount)}" for transfer in transfers]

    return (
        f"{header}\n\n"
        f"{highlights}\n\n"
        f"{tr('pretty_results_title')}\n"
        f"{'\n'.join(standings)}\n\n"
        f"{tr('calc_transfers_header')}\n"
        f"{'\n'.join(transfer_lines)}\n\n"
        f"{tr('calc_summary', count=len(transfers), total=eur(total))}\n"
        f"{tr('pretty_results_footer')}"
    )


def render_basic_transfers(header: str, transfers: list[Transfer]) -> str:
    total = sum((transfer.amount for transfer in transfers), Decimal(0)).quantize(MONEY_Q)
    transfer_lines = [f"{index}. {transfer}" for index, transfer in enumerate(transfers, start=1)]
    return (
        f"{header}\n\n"
        f"{tr('calc_transfers_header')}\n"
        f"{'\n'.join(transfer_lines)}\n\n"
        f"{tr('calc_summary', count=len(transfers), total=eur(total))}"
    )


def render_fee_breakdown(fee: FeeBreakdown) -> str:
    mode = tr(f"fee_mode_{fee.fee_type}")
    transfer_lines = [f"{transfer.frm} -> {transfer.to} {eur(transfer.amount)}" for transfer in fee.transfers]
    if not transfer_lines:
        transfer_lines = [tr("fee_no_payers")]
    return (
        f"{tr('fee_calc_header')}\n"
        f"{tr('fee_calc_summary', mode=mode, total=eur(fee.total), dealer=fee.dealer_name)}\n"
        f"{'\n'.join(transfer_lines)}"
    )


def render_saved_groups(groups: list[SavedGroupSnapshot]) -> str:
    if not groups:
        return tr("groups_empty")

    lines = [tr("groups_title")]
    for group in groups:
        players = ", ".join(group.player_names)
        lines.append(tr("groups_item", name=group.name, count=len(group.player_names), players=players))
    return "\n".join(lines)


def render_history(entries: list[GameHistoryEntry]) -> str:
    if not entries:
        return tr("history_empty")

    lines = [tr("history_title")]
    for entry in entries:
        date = (entry.finalized_at or entry.created_at).strftime("%d %b")
        players = ", ".join(entry.players)
        lines.append(
            tr(
                "history_item",
                date=date,
                player_count=entry.player_count,
                total_pot=eur(entry.total_pot),
                players=players,
            )
        )
    return "\n".join(lines)


def render_stats(entries: list[PlayerStatsEntry]) -> str:
    if not entries:
        return tr("stats_empty")

    rows = [
        ("Игрок", "Игр", "Итог", "Средн."),
        ("-" * 14, "---", "----------", "----------"),
    ]
    for entry in entries:
        rows.append(
            (
                _fit(entry.player_name, 14),
                str(entry.games_played),
                _signed_money(entry.total_net),
                _signed_money(entry.average_net),
            )
        )
    table = _format_table(rows)
    return f"{tr('stats_title')}\n<pre>{escape(table)}</pre>"


def render_stats_basic(entries: list[PlayerStatsEntry]) -> str:
    if not entries:
        return tr("stats_empty")

    return render_stats(entries)


def render_player_stats(entry: PlayerStatsEntry | None) -> str:
    if entry is None:
        return tr("stats_empty")

    main_rows = [
        ("Игр", str(entry.games_played)),
        ("Итог", _signed_money(entry.total_net)),
        ("Средн. итог", _signed_money(entry.average_net)),
        ("Плюс/минус", f"{entry.wins}/{entry.losses}"),
        ("Средн. вход", eur(entry.average_buyin)),
        ("Средн. выход", eur(entry.average_out)),
    ]
    extras = [
        f"Докупки: {entry.rebuys} всего; в {entry.games_with_rebuys} играх",
        f"Входов за игру: {_format_ratio(entry.buyin_entries, entry.games_played)}",
    ]
    if entry.common_buyins:
        extras.append(f"Типичные входы: {', '.join(eur(amount) for amount in entry.common_buyins)}")
    if entry.average_duration_minutes is not None:
        extras.append(f"Средняя длительность игры: {_format_duration(entry.average_duration_minutes)}")
    if entry.last_played_at is not None:
        extras.append(f"Последняя игра: {entry.last_played_at.strftime('%d.%m.%Y')}")

    rows = [("Показатель", "Значение"), ("-" * 12, "-" * 12), *main_rows]
    return (
        f"<b>Статистика {escape(entry.player_name)}</b>\n"
        f"<pre>{escape(_format_table(rows))}</pre>\n"
        f"<b>Дополнительно</b>\n"
        + "\n".join(f"• {escape(item)}" for item in extras)
    )


def render_calc_with_stats(
    header: str,
    highlights: str,
    game: Game,
    transfers: list[Transfer],
    stats_text: str,
) -> str:
    return f"{render_transfers(header, highlights, game, transfers)}\n\n{stats_text}"


def render_basic_calc_with_stats(
    header: str,
    transfers: list[Transfer],
    stats_text: str,
) -> str:
    return f"{render_basic_transfers(header, transfers)}\n\n{stats_text}"


def _render_stats_card(index: int, entry: PlayerStatsEntry) -> str:
    net_label = _stats_net_label(entry.total_net)
    return (
        f"\n<b>{index}. {entry.player_name}</b>\n"
        f"{net_label} {eur(entry.total_net)}\n"
        f"Игры: {entry.games_played} | Средний итог: {eur(entry.average_net)}\n"
        f"Плюсовых: {entry.wins} | Минусовых: {entry.losses}"
    )


def _render_stats_basic_row(entry: PlayerStatsEntry) -> str:
    net_label = _stats_net_label(entry.total_net)
    return f"• <b>{entry.player_name}</b> {net_label} {eur(entry.total_net)} | игр: {entry.games_played}"


def _stats_net_label(amount: Decimal) -> str:
    if amount > 0:
        return "+"
    if amount < 0:
        return "-"
    return "="


def _signed_money(amount: Decimal) -> str:
    sign = "+" if amount > 0 else ""
    return f"{sign}{eur(amount)}"


def _format_table(rows: list[tuple[str, ...]]) -> str:
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    return "\n".join(
        "  ".join(value.ljust(widths[index]) for index, value in enumerate(row)).rstrip()
        for row in rows
    )


def _fit(value: str, width: int) -> str:
    if len(value) <= width:
        return value
    return f"{value[: width - 1]}…"


def _format_ratio(value: int, total: int) -> str:
    if total <= 0:
        return "0"
    return f"{value / total:.1f}"


def _format_duration(minutes: int) -> str:
    hours, remainder = divmod(minutes, 60)
    if hours and remainder:
        return f"{hours} ч {remainder} мин"
    if hours:
        return f"{hours} ч"
    return f"{remainder} мин"
