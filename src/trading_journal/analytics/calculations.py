"""Pure, deterministic analytics calculations.

Every function here is free of I/O: it takes plain values and returns
plain values, so the numbers can be tested against known inputs.

Definitions used throughout (also documented in the README):

* A trade is **eligible** when it is closed and has a net P&L.
* **Break-even** means net P&L equals exactly zero; break-even trades are
  counted in the win-rate denominator but are neither wins nor losses.
* **Profit factor** is gross profits divided by the absolute value of
  gross losses, and ``None`` when the denominator is zero.
* **Expectancy** is the mean net P&L per eligible closed trade.
* **Max drawdown** is the largest peak-to-trough decline of the realized
  equity curve, never the largest single losing trade (reported
  separately).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

ZERO = Decimal("0")
HUNDRED = Decimal("100")


@dataclass(frozen=True, slots=True)
class TradeRow:
    """The subset of a trade the calculations need."""

    trade_id: Any
    entry_time: datetime | None
    exit_time: datetime | None
    net_pnl: Decimal | None
    gross_pnl: Decimal | None = None
    commission: Decimal | None = None
    swap: Decimal | None = None
    other_fees: Decimal | None = None
    initial_risk_amount: Decimal | None = None
    realized_r_multiple: Decimal | None = None
    planned_reward_risk_ratio: Decimal | None = None


@dataclass(frozen=True, slots=True)
class Summary:
    """Trade counts, money totals, and headline ratios."""

    total: int
    closed: int
    eligible: int
    winning: int
    losing: int
    breakeven: int

    gross_profit: Decimal
    gross_loss: Decimal
    net_pnl: Decimal
    total_commission: Decimal
    total_swap: Decimal
    total_other_fees: Decimal

    win_rate: Decimal | None
    profit_factor: Decimal | None
    expectancy: Decimal | None
    average_win: Decimal | None
    average_loss: Decimal | None
    average_pnl: Decimal | None
    largest_win: Decimal | None
    largest_loss: Decimal | None

    average_realized_r: Decimal | None
    total_realized_r: Decimal | None
    trades_with_r: int

    max_consecutive_wins: int
    max_consecutive_losses: int


@dataclass(frozen=True, slots=True)
class CurvePoint:
    timestamp: datetime
    trade_id: Any
    cumulative_pnl: Decimal
    equity: Decimal
    drawdown: Decimal


@dataclass(frozen=True, slots=True)
class DrawdownResult:
    max_drawdown: Decimal
    max_drawdown_percentage: Decimal | None
    max_drawdown_start: datetime | None
    max_drawdown_end: datetime | None
    current_drawdown: Decimal
    current_drawdown_percentage: Decimal | None


def ratio(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    """Division that returns ``None`` instead of raising on zero."""
    if denominator == ZERO:
        return None
    return numerator / denominator


def percentage(part: Decimal, whole: Decimal) -> Decimal | None:
    """``part / whole`` expressed in percent, or ``None`` when undefined."""
    if whole == ZERO:
        return None
    return (part / whole) * HUNDRED


def summarize(*, total: int, closed: int, rows: Sequence[TradeRow]) -> Summary:
    """Compute headline statistics for a set of trades."""
    profits = [row.net_pnl for row in rows if row.net_pnl is not None]

    winning = [value for value in profits if value > ZERO]
    losing = [value for value in profits if value < ZERO]

    gross_profit = sum(winning, ZERO)
    gross_loss = abs(sum(losing, ZERO))
    net_pnl = sum(profits, ZERO)

    with_pnl = len(profits)
    win_rate = percentage(Decimal(len(winning)), Decimal(with_pnl))
    profit_factor = ratio(gross_profit, gross_loss)
    expectancy = ratio(net_pnl, Decimal(with_pnl))

    r_values = [
        row.realized_r_multiple
        for row in rows
        if row.realized_r_multiple is not None
    ]
    total_r = sum(r_values, ZERO) if r_values else None

    max_wins, max_losses = _streaks(profits)

    return Summary(
        total=total,
        closed=closed,
        eligible=with_pnl,
        winning=len(winning),
        losing=len(losing),
        breakeven=with_pnl - len(winning) - len(losing),
        gross_profit=gross_profit,
        gross_loss=gross_loss,
        net_pnl=net_pnl,
        total_commission=sum(
            (row.commission for row in rows if row.commission is not None),
            ZERO,
        ),
        total_swap=sum(
            (row.swap for row in rows if row.swap is not None), ZERO
        ),
        total_other_fees=sum(
            (row.other_fees for row in rows if row.other_fees is not None),
            ZERO,
        ),
        win_rate=win_rate,
        profit_factor=profit_factor,
        expectancy=expectancy,
        average_win=ratio(gross_profit, Decimal(len(winning))),
        average_loss=ratio(gross_loss, Decimal(len(losing))),
        average_pnl=expectancy,
        largest_win=max(winning) if winning else None,
        largest_loss=min(losing) if losing else None,
        average_realized_r=ratio(total_r, Decimal(len(r_values)))
        if r_values
        else None,
        total_realized_r=total_r,
        trades_with_r=len(r_values),
        max_consecutive_wins=max_wins,
        max_consecutive_losses=max_losses,
    )


def _streaks(profits: Sequence[Decimal]) -> tuple[int, int]:
    """Longest runs of positive and of negative outcomes, in time order."""
    max_wins = current_wins = 0
    max_losses = current_losses = 0

    for value in profits:
        if value > ZERO:
            current_wins += 1
            current_losses = 0
        elif value < ZERO:
            current_losses += 1
            current_wins = 0
        else:
            current_wins = 0
            current_losses = 0
        max_wins = max(max_wins, current_wins)
        max_losses = max(max_losses, current_losses)

    return max_wins, max_losses


def build_equity_curve(
    rows: Iterable[TradeRow],
    starting_balance: Decimal | None = None,
) -> tuple[CurvePoint, ...]:
    """Chronologically ordered realized-equity curve.

    Trades are ordered by exit time (ties broken by trade id) so the curve
    is deterministic. Trades without an exit time are excluded because
    they cannot be placed on a time axis.
    """
    ordered = sorted(
        (row for row in rows if row.net_pnl is not None and row.exit_time),
        key=lambda row: (row.exit_time, str(row.trade_id)),
    )

    base = starting_balance if starting_balance is not None else ZERO
    cumulative = ZERO
    peak = base
    points: list[CurvePoint] = []

    for row in ordered:
        cumulative += row.net_pnl
        equity = base + cumulative
        peak = max(peak, equity)
        points.append(
            CurvePoint(
                timestamp=row.exit_time,
                trade_id=row.trade_id,
                cumulative_pnl=cumulative,
                equity=equity,
                drawdown=peak - equity,
            )
        )

    return tuple(points)


def max_drawdown(
    curve: Sequence[CurvePoint],
    starting_balance: Decimal | None = None,
) -> DrawdownResult:
    """Peak-to-trough drawdown of an equity curve.

    Percentages are relative to the running peak equity. When no starting
    balance is known and the peak never rises above zero, the percentage
    is ``None`` rather than an invented number.
    """
    base = starting_balance if starting_balance is not None else ZERO

    running_peak = base
    running_peak_time: datetime | None = None

    best = ZERO
    best_start: datetime | None = None
    best_end: datetime | None = None
    best_peak = base

    for point in curve:
        if point.equity > running_peak:
            running_peak = point.equity
            running_peak_time = point.timestamp

        drawdown = running_peak - point.equity
        if drawdown > best:
            best = drawdown
            best_start = running_peak_time
            best_end = point.timestamp
            best_peak = running_peak

    current = ZERO
    current_pct: Decimal | None = None
    if curve:
        final_peak = max(base, max(point.equity for point in curve))
        current = final_peak - curve[-1].equity
        current_pct = percentage(current, final_peak) if final_peak else None

    return DrawdownResult(
        max_drawdown=best,
        max_drawdown_percentage=(
            percentage(best, best_peak)
            if best_peak
            else (ZERO if best == ZERO else None)
        ),
        max_drawdown_start=best_start,
        max_drawdown_end=best_end,
        current_drawdown=current,
        current_drawdown_percentage=current_pct,
    )


def summarize_groups(
    groups: Mapping[str, Sequence[TradeRow]],
) -> list[tuple[str, Summary]]:
    """Summarize each group, ordered by key."""
    results: list[tuple[str, Summary]] = []
    for key in sorted(groups):
        rows = groups[key]
        results.append(
            (key, summarize(total=len(rows), closed=len(rows), rows=rows))
        )
    return results


def period_series(
    rows: Iterable[TradeRow],
    key_of: Callable[[TradeRow], str],
) -> list[tuple[str, int, Decimal, Decimal]]:
    """Aggregate net P&L per period.

    Returns ``(period, trades, net_pnl, cumulative_pnl)`` ordered by
    period. ISO-style keys (``YYYY-MM-DD`` / ``YYYY-MM``) sort
    chronologically.
    """
    buckets: dict[str, list[TradeRow]] = {}
    for row in rows:
        if row.net_pnl is None or not row.exit_time:
            continue
        buckets.setdefault(key_of(row), []).append(row)

    results: list[tuple[str, int, Decimal, Decimal]] = []
    cumulative = ZERO
    for period in sorted(buckets):
        bucket = buckets[period]
        net = sum(
            (row.net_pnl for row in bucket if row.net_pnl is not None), ZERO
        )
        cumulative += net
        results.append((period, len(bucket), net, cumulative))

    return results
