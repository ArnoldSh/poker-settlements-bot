from __future__ import annotations

from decimal import Decimal
from html import escape

from poker_bot.domain import FeeBreakdown, Game, Transfer
from poker_bot.formatting import MONEY_Q, eur
from poker_bot.i18n import tr
from poker_bot.store import GameAmountEntry, GameHistoryEntry, PlayerStatsEntry, SavedGroupSnapshot, VsStatsEntry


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
    transfer_lines = [f"{transfer.frm} -> {transfer.to} {eur(transfer.amount)}" for transfer in fee.transfers]
    if not transfer_lines:
        transfer_lines = [tr("fee_no_payers")]
    return (
        f"{tr('fee_calc_header')}\n"
        f"{tr('fee_calc_summary', value=eur(fee.fee_value), total=eur(fee.total), dealer=fee.dealer_name)}\n"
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
        ("Игрок", "Игр", "Win/Lose", "Winrate", "Итог", "Avg/game"),
    ]
    for entry in entries:
        rows.append(
            (
                _fit(entry.player_name, 12),
                str(entry.games_played),
                f"{entry.wins}/{entry.losses}",
                _format_winrate(entry),
                _signed_money(entry.total_net),
                _signed_money(entry.average_net),
            )
        )
    table = _format_table(rows)
    return _html_table("СТАТИСТИКА ЧАТА", table)


def render_stats_basic(entries: list[PlayerStatsEntry]) -> str:
    if not entries:
        return tr("stats_empty")

    return render_stats(entries)


def render_player_stats(
    entry: PlayerStatsEntry | None,
    *,
    include_game_dates: bool = False,
) -> str:
    if entry is None:
        return tr("stats_empty")

    result_rows = [
        ("Игр", str(entry.games_played)),
        ("Win / Lose / Draw", f"{entry.wins}/{entry.losses}/{entry.draws}"),
        ("Winrate", _format_winrate(entry)),
        ("Общий итог", _signed_money(entry.total_net)),
        ("Средний итог", _signed_money(entry.average_net)),
        ("Median итог", _signed_money(entry.median_net)),
        ("Max win", _signed_money(entry.max_win)),
        ("Max lose", _signed_money(entry.max_loss)),
        ("Сумма всех win", _signed_money(entry.total_wins)),
        ("Сумма всех lose", _signed_money(entry.total_losses)),
        ("Profit factor", _format_decimal(entry.profit_factor)),
        ("ROI", _format_percent(entry.roi_percent)),
    ]
    buyin_rows = [
        ("Общий buy-in", eur(entry.total_buyin)),
        ("Средний buy-in / game", eur(entry.average_buyin)),
        ("Min buy-in / game", eur(entry.min_buyin)),
        ("Max buy-in / game", eur(entry.max_buyin)),
        ("Средний разовый buy-in", eur(entry.average_single_buyin)),
        ("Max разовый buy-in", eur(entry.max_single_buyin)),
        ("Всего входов", str(entry.buyin_entries)),
        ("Входов за игру", _format_ratio(entry.buyin_entries, entry.games_played)),
        ("Rebuys", str(entry.rebuys)),
        ("Игр с rebuys", str(entry.games_with_rebuys)),
    ]
    if entry.common_buyins:
        buyin_rows.append(("Частые buy-in", ", ".join(eur(amount) for amount in entry.common_buyins)))

    event_rows = [
        ("First win", _format_event(entry.first_win_at, entry.first_win_amount)),
        ("Last win", _format_event(entry.last_win_at, entry.last_win_amount)),
        ("First lose", _format_event(entry.first_loss_at, entry.first_loss_amount)),
        ("Last lose", _format_event(entry.last_loss_at, entry.last_loss_amount)),
        ("Последняя игра", _format_event(entry.last_played_at, entry.last_game_amount)),
        ("Текущая серия", _format_streak(entry.current_streak_kind, entry.current_streak)),
        ("Max win streak", f"{entry.max_win_streak} win"),
        ("Max lose streak", f"{entry.max_loss_streak} lose"),
    ]
    game_rows = [
        ("Первая игра", _format_date(entry.first_played_at)),
        ("Последняя игра", _format_date(entry.last_played_at)),
        ("Период активности", _format_active_period(entry.first_played_at, entry.last_played_at)),
        ("Средняя длительность", _format_optional_duration(entry.average_duration_minutes)),
        ("Самая короткая", _format_optional_duration(entry.min_duration_minutes)),
        ("Самая длинная", _format_optional_duration(entry.max_duration_minutes)),
        ("Длительность учтена", f"{entry.duration_games_count} из {entry.games_played} игр"),
        ("Средний банк игры", eur(entry.average_game_pot)),
        ("Максимальный банк", eur(entry.max_game_pot)),
    ]

    sections = [
        f"СТАТИСТИКА {entry.player_name}",
        "",
        "РЕЗУЛЬТАТЫ",
        _format_key_value_table(result_rows),
        "",
        "BUY-IN",
        _format_key_value_table(buyin_rows),
        "",
        "WIN / LOSE",
        _format_key_value_table(event_rows),
        "",
        "ИГРЫ",
        _format_key_value_table(game_rows),
    ]
    if entry.frequent_players:
        frequent_rows = [
            (player_name, f"{games_count} совместных игр")
            for player_name, games_count in entry.frequent_players[:10]
        ]
        sections.extend(
            [
                "",
                "ЧАСТЫЕ СОПЕРНИКИ",
                _format_key_value_table(frequent_rows),
            ]
        )
    if include_game_dates and entry.game_dates:
        sections.extend(
            [
                "",
                "ДАТЫ ВСЕХ ИГР",
                "\n".join(
                    f"{index}. {_format_date(played_at)}"
                    for index, played_at in enumerate(entry.game_dates, start=1)
                ),
            ]
        )
    return f"<pre>{escape('\n'.join(sections))}</pre>"


def render_vs_stats(entry: VsStatsEntry) -> str:
    rows = [("Игрок", "Buy-in", "Out", "Итог", "Avg/game")]
    for player in (entry.first, entry.second):
        rows.append(
            (
                _fit(player.player_name, 14),
                eur(player.total_buyin),
                eur(player.total_out),
                _signed_money(player.total_net),
                _signed_money(player.average_net),
            )
        )
    difference = entry.first.total_net - entry.second.total_net
    if difference == 0:
        comparison = "Итоги равны"
    else:
        leader = entry.first if difference > 0 else entry.second
        comparison = f"{leader.player_name} выше на {eur(abs(difference))}"
    content = "\n".join(
        [
            f"VS: {entry.first.player_name} / {entry.second.player_name}",
            f"Общих игр: {entry.games_played}",
            "",
            _format_table(rows),
            "",
            comparison,
        ]
    )
    return f"<pre>{escape(content)}</pre>"


def render_stats_help() -> str:
    return """<b>Справка по /stats</b>

<b>Команды</b>
<code>/stats</code> — ваша личная статистика.
<code>/stats all</code> — компактная таблица игроков текущего чата.
<code>/stats vs @player</code> — вы против указанного игрока.
<code>/stats vs @player1 @player2</code> — сравнение двух игроков.
<code>/stats @player</code> — статистика игрока по всем чатам (только админ).
<code>/stats help</code> — эта справка.

<b>Результаты</b>
• <b>Игр</b> — число закрытых игр игрока.
• <b>Win / Lose / Draw</b> — игры с положительным, отрицательным и нулевым итогом. Например, выход €140 при buy-in €100 — win +€40.
• <b>Winrate</b> — win / (win + lose). Draw не входит. Пример: 6 win и 4 lose = 60%.
• <b>Общий итог</b> — сумма всех результатов: Σ(out − buy-in).
• <b>Средний итог</b> — общий итог / количество игр.
• <b>Median итог</b> — центральный результат после сортировки; меньше зависит от одного большого win/lose.
• <b>Max win / Max lose</b> — лучший и худший результат одной игры.
• <b>Сумма всех win / lose</b> — отдельно сумма плюсовых и минусовых результатов.
• <b>Profit factor</b> — сумма win / модуль суммы lose. Например, €300 / €200 = 1,50.
• <b>ROI</b> — общий итог / общий buy-in × 100%. Например, +€100 при buy-in €1000 = +10%.

<b>Buy-in</b>
• <b>Общий buy-in</b> — сумма закупов за все игры.
• <b>Средний / Min / Max buy-in за игру</b> — статистика полного закупа игрока в каждой игре.
• <b>Средний / Max разовый buy-in</b> — статистика отдельных входов и докупок.
• <b>Всего входов</b> — начальные входы плюс rebuys.
• <b>Входов за игру</b> — среднее число входов.
• <b>Rebuys</b> — все входы после первого в каждой игре.
• <b>Игр с rebuys</b> — игры, где входов было больше одного.
• <b>Частые buy-in</b> — три наиболее часто встречающиеся суммы отдельных входов.

<b>Win / Lose и игры</b>
• <b>First / Last win/lose</b> — первая и последняя по дате игра соответствующего типа и её результат.
• <b>Последняя игра</b> — дата и итог самой поздней игры.
• <b>Текущая серия</b> — непрерывная серия win или lose; draw прерывает серию.
• <b>Max win/lose streak</b> — самая длинная серия.
• <b>Первая / Последняя игра</b> — крайние даты всех игр, включая импортированные.
• <b>Период активности</b> — дней между первой и последней игрой.
• <b>Средняя / короткая / длинная длительность</b> — время от создания игры до /calc. Старые и импортированные интервалы 0–1 минута не учитываются.
• <b>Длительность учтена</b> — размер достоверной выборки времени, например 8 из 20 игр.
• <b>Средний / максимальный банк</b> — сумма buy-in всех участников игры.
• <b>Частые соперники</b> — количество совместных игр, по убыванию; при равенстве — по имени.

<b>VS-статистика</b>
Учитываются только закрытые игры текущего чата, где участвовали оба игрока. Для каждого суммируются buy-in, out и денежный итог только этих общих игр. Avg/game — средний итог по общей выборке. Оба игрока могут одновременно быть в плюсе или минусе, потому что в игре могли участвовать другие люди."""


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


def _signed_money(amount: Decimal) -> str:
    sign = "+" if amount > 0 else ""
    return f"{sign}{eur(amount)}"


def _format_winrate(entry: PlayerStatsEntry) -> str:
    decided = entry.wins + entry.losses
    if decided == 0:
        return "0%"
    return f"{entry.wins / decided * 100:.1f}%".replace(".", ",")


def _format_decimal(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return f"{value:.2f}".replace(".", ",")


def _format_percent(value: Decimal | None) -> str:
    if value is None:
        return "—"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.1f}%".replace(".", ",")


def _format_date(value) -> str:
    return value.strftime("%d.%m.%Y") if value is not None else "—"


def _format_event(played_at, amount: Decimal | None) -> str:
    if played_at is None or amount is None:
        return "—"
    return f"{played_at.strftime('%d.%m.%Y')}  {_signed_money(amount)}"


def _format_streak(kind: str | None, count: int) -> str:
    if kind is None or count <= 0:
        return "—"
    return f"{count} {kind}"


def _format_active_period(first_played_at, last_played_at) -> str:
    if first_played_at is None or last_played_at is None:
        return "—"
    return f"{max(0, (last_played_at.date() - first_played_at.date()).days)} дней"


def _format_optional_duration(minutes: int | None) -> str:
    return _format_duration(minutes) if minutes is not None else "—"


def _format_key_value_table(rows: list[tuple[str, str]]) -> str:
    width = max(len(label) for label, _value in rows)
    return "\n".join(f"{label.ljust(width)}  {value}" for label, value in rows)


def _html_table(title: str, table: str) -> str:
    return f"<pre>{escape(f'{title}\n\n{table}')}</pre>"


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
    return f"{value / total:.1f}".replace(".", ",")


def _format_duration(minutes: int) -> str:
    hours, remainder = divmod(minutes, 60)
    if hours and remainder:
        return f"{hours} ч {remainder} мин"
    if hours:
        return f"{hours} ч"
    return f"{remainder} мин"
