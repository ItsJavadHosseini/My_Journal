"""Schemas for analytics responses.

Every metric returned here is documented in the README ("Analytics
formulas"). ``None`` means "not computable from the available data"
(for example a profit factor with zero gross losses).
"""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from trading_journal.schemas.common import APIModel, Money


class AnalyticsOverview(APIModel):
    account_id: UUID
    start_date: date | None
    end_date: date | None

    total_trades: int
    closed_trades: int
    open_trades: int
    trades_with_pnl: int

    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate: Money

    gross_profit: Money
    gross_loss: Money
    net_pnl: Money
    total_commission: Money
    total_swap: Money
    total_other_fees: Money
    profit_factor: Money
    expectancy: Money

    average_win: Money
    average_loss: Money
    average_trade_pnl: Money
    largest_win: Money
    largest_loss: Money

    average_realized_r: Money
    total_realized_r: Money
    trades_with_realized_r: int

    max_consecutive_wins: int
    max_consecutive_losses: int

    max_drawdown: Money
    max_drawdown_percentage: Money


class PnLSummary(APIModel):
    """Net/gross P&L totals with cost breakdown for a scope."""

    account_id: UUID
    start_date: date | None
    end_date: date | None
    trades: int
    gross_profit: Money
    gross_loss: Money
    total_commission: Money
    total_swap: Money
    total_other_fees: Money
    net_pnl: Money
    profit_factor: Money
    expectancy: Money


class PeriodPnL(APIModel):
    """P&L for one day or month."""

    period: str
    trades: int
    net_pnl: Money
    cumulative_pnl: Money


class GroupStat(APIModel):
    """Performance grouped by symbol, strategy, setup, session, etc."""

    key: str
    trades: int
    closed_trades: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate: Money
    net_pnl: Money
    gross_profit: Money
    gross_loss: Money
    average_pnl: Money
    profit_factor: Money
    largest_win: Money
    largest_loss: Money
    total_realized_r: Money


class DrawdownPoint(APIModel):
    timestamp: datetime
    cumulative_pnl: Money
    equity: Money
    drawdown: Money


class DrawdownReport(APIModel):
    """Drawdown computed from a chronologically ordered equity curve.

    ``max_drawdown`` is peak-to-trough of the realized equity curve, never
    the largest single losing trade. ``largest_single_trade_loss`` is
    reported separately as the trade-level figure.
    """

    account_id: UUID
    starting_balance: Money
    max_drawdown: Money
    max_drawdown_percentage: Money
    max_drawdown_start: datetime | None
    max_drawdown_end: datetime | None
    current_drawdown: Money
    current_drawdown_percentage: Money
    largest_single_trade_loss: Money
    curve: list[DrawdownPoint]


class RiskMetric(APIModel):
    """Realized risk statistics for closed trades."""

    account_id: UUID
    trades_with_risk: int
    total_initial_risk: Money
    average_initial_risk: Money
    average_risk_percentage: Money
    total_realized_r: Money
    average_realized_r: Money
    best_r_multiple: Money
    worst_r_multiple: Money
    risk_reward_violations: int
    average_planned_reward_risk: Money
    open_positions: int
    open_positions_with_risk: int


class RuleViolationStat(APIModel):
    rule: str
    count: int
    trades: int


class RuleViolationReport(APIModel):
    account_id: UUID
    journal_entries: int
    trades_with_violations: int
    violation_rate: Money
    total_violations: int
    most_common_rule: str | None
    violations: list[RuleViolationStat]
