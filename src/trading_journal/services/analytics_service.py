"""Analytics service.

Scope rules (documented in the README):

* closed trades are selected by ``exit_time`` - the moment the result was
  realized;
* trades without an exit are selected by ``entry_time``;
* both bounds are UTC, ``start`` inclusive and ``end`` exclusive.

All computation happens in :mod:`trading_journal.analytics.calculations`;
this module only loads data and shapes the results.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from trading_journal.analytics.calculations import (
    TradeRow,
    build_equity_curve,
    max_drawdown,
    period_series,
    percentage,
    ratio,
    summarize,
    summarize_groups,
)
from trading_journal.models import Account, Trade
from trading_journal.schemas.analytics import (
    AnalyticsOverview,
    DrawdownPoint,
    DrawdownReport,
    GroupStat,
    PeriodPnL,
    PnLSummary,
    RiskMetric,
    RuleViolationReport,
    RuleViolationStat,
)
from trading_journal.services.mappers import to_trade_row

ZERO = Decimal("0")

#: Supported grouping keys for the ``by-*`` endpoints.
GROUP_FIELDS = (
    "symbol",
    "strategy",
    "setup",
    "session",
    "direction",
    "weekday",
)


@dataclass(frozen=True)
class Scope:
    """An account plus an optional half-open UTC time range."""

    account_id: UUID
    start: datetime | None
    end: datetime | None


class AnalyticsService:
    """Compute trading analytics for one account."""

    def __init__(self, session: Session) -> None:
        self.session = session

    # --- data loading ---------------------------------------------------

    def _account(self, scope: Scope) -> Account:
        account = self.session.get(Account, str(scope.account_id))
        if account is None:
            from trading_journal.core.errors import NotFoundError

            raise NotFoundError(f"Account {scope.account_id} was not found.")
        return account

    def load_trades(self, scope: Scope) -> list[Trade]:
        """All trades in scope, ordered chronologically."""
        stmt = select(Trade).where(Trade.account_id == str(scope.account_id))

        if scope.start is not None or scope.end is not None:
            closed_clause = []
            open_clause = []
            if scope.start is not None:
                closed_clause.append(Trade.exit_time >= scope.start)
                open_clause.append(Trade.entry_time >= scope.start)
            if scope.end is not None:
                closed_clause.append(Trade.exit_time < scope.end)
                open_clause.append(Trade.entry_time < scope.end)

            stmt = stmt.where(
                or_(
                    and_(Trade.exit_time.isnot(None), *closed_clause),
                    and_(Trade.exit_time.is_(None), *open_clause),
                )
            )

        stmt = stmt.order_by(Trade.entry_time, Trade.trade_id)
        return list(self.session.scalars(stmt).unique())

    def _rows(self, trades: list[Trade]) -> list[TradeRow]:
        return [to_trade_row(trade) for trade in trades]

    # --- endpoints ------------------------------------------------------

    def overview(self, scope: Scope) -> AnalyticsOverview:
        """Headline metrics for an account and date range."""
        self._account(scope)
        trades = self.load_trades(scope)
        rows = self._rows(trades)

        eligible = [row for row in rows if row.net_pnl is not None]
        summary = summarize(
            total=len(trades),
            closed=sum(1 for trade in trades if trade.is_closed),
            rows=eligible,
        )

        curve = build_equity_curve(rows, self._starting_balance(scope))
        drawdown = max_drawdown(curve, self._starting_balance(scope))

        return AnalyticsOverview(
            account_id=scope.account_id,
            start_date=scope.start.date() if scope.start else None,
            end_date=scope.end.date() if scope.end else None,
            total_trades=summary.total,
            closed_trades=summary.closed,
            open_trades=sum(1 for trade in trades if trade.status == "open"),
            trades_with_pnl=summary.eligible,
            winning_trades=summary.winning,
            losing_trades=summary.losing,
            breakeven_trades=summary.breakeven,
            win_rate=summary.win_rate,
            gross_profit=summary.gross_profit,
            gross_loss=summary.gross_loss,
            net_pnl=summary.net_pnl,
            total_commission=summary.total_commission,
            total_swap=summary.total_swap,
            total_other_fees=summary.total_other_fees,
            profit_factor=summary.profit_factor,
            expectancy=summary.expectancy,
            average_win=summary.average_win,
            average_loss=summary.average_loss,
            average_trade_pnl=summary.average_pnl,
            largest_win=summary.largest_win,
            largest_loss=summary.largest_loss,
            average_realized_r=summary.average_realized_r,
            total_realized_r=summary.total_realized_r,
            trades_with_realized_r=summary.trades_with_r,
            max_consecutive_wins=summary.max_consecutive_wins,
            max_consecutive_losses=summary.max_consecutive_losses,
            max_drawdown=drawdown.max_drawdown,
            max_drawdown_percentage=drawdown.max_drawdown_percentage,
        )

    def pnl(self, scope: Scope) -> PnLSummary:
        """Gross/net P&L with the cost breakdown, without double counting."""
        self._account(scope)
        trades = self.load_trades(scope)
        rows = self._rows(trades)
        eligible = [row for row in rows if row.net_pnl is not None]
        summary = summarize(
            total=len(trades),
            closed=sum(1 for trade in trades if trade.is_closed),
            rows=eligible,
        )

        return PnLSummary(
            account_id=scope.account_id,
            start_date=scope.start.date() if scope.start else None,
            end_date=scope.end.date() if scope.end else None,
            trades=summary.eligible,
            gross_profit=summary.gross_profit,
            gross_loss=summary.gross_loss,
            total_commission=summary.total_commission,
            total_swap=summary.total_swap,
            total_other_fees=summary.total_other_fees,
            net_pnl=summary.net_pnl,
            profit_factor=summary.profit_factor,
            expectancy=summary.expectancy,
        )

    def daily(self, scope: Scope) -> list[PeriodPnL]:
        """Net P&L per calendar day (by exit date), cumulative."""
        return self._series(scope, lambda row: _period(row, "%Y-%m-%d"))

    def monthly(self, scope: Scope) -> list[PeriodPnL]:
        """Net P&L per calendar month (by exit date), cumulative."""
        return self._series(scope, lambda row: _period(row, "%Y-%m"))

    def _series(
        self, scope: Scope, key_of: Callable[[TradeRow], str]
    ) -> list[PeriodPnL]:
        trades = self.load_trades(scope)
        rows = self._rows(trades)
        return [
            PeriodPnL(
                period=period,
                trades=count,
                net_pnl=net,
                cumulative_pnl=cumulative,
            )
            for period, count, net, cumulative in period_series(rows, key_of)
        ]

    def grouped(self, scope: Scope, field: str) -> list[GroupStat]:
        """Performance grouped by symbol, strategy, setup, etc."""
        if field not in GROUP_FIELDS:
            from trading_journal.core.errors import ValidationError

            raise ValidationError(
                f"Unknown grouping {field!r}; expected one of "
                f"{', '.join(GROUP_FIELDS)}."
            )

        trades = self.load_trades(scope)
        key_of = _group_key(field)

        groups: dict[str, list[TradeRow]] = {}
        for trade in trades:
            groups.setdefault(key_of(trade), []).append(to_trade_row(trade))

        results: list[GroupStat] = []
        for key, summary in summarize_groups(groups):
            results.append(
                GroupStat(
                    key=key,
                    trades=summary.total,
                    closed_trades=summary.closed,
                    winning_trades=summary.winning,
                    losing_trades=summary.losing,
                    breakeven_trades=summary.breakeven,
                    win_rate=summary.win_rate,
                    net_pnl=summary.net_pnl,
                    gross_profit=summary.gross_profit,
                    gross_loss=summary.gross_loss,
                    average_pnl=summary.average_pnl,
                    profit_factor=summary.profit_factor,
                    largest_win=summary.largest_win,
                    largest_loss=summary.largest_loss,
                    total_realized_r=summary.total_realized_r,
                )
            )
        return results

    def drawdown(self, scope: Scope) -> DrawdownReport:
        """Drawdown from the realized equity curve plus the trade-level
        largest loss (reported separately, never substituted)."""
        self._account(scope)
        trades = self.load_trades(scope)
        rows = self._rows(trades)

        starting = self._starting_balance(scope)
        curve = build_equity_curve(rows, starting)
        result = max_drawdown(curve, starting)

        losses = [row.net_pnl for row in rows if row.net_pnl is not None]
        largest_loss = min(losses) if losses else None

        return DrawdownReport(
            account_id=scope.account_id,
            starting_balance=starting,
            max_drawdown=result.max_drawdown,
            max_drawdown_percentage=result.max_drawdown_percentage,
            max_drawdown_start=result.max_drawdown_start,
            max_drawdown_end=result.max_drawdown_end,
            current_drawdown=result.current_drawdown,
            current_drawdown_percentage=result.current_drawdown_percentage,
            largest_single_trade_loss=largest_loss,
            curve=[
                DrawdownPoint(
                    timestamp=point.timestamp,
                    cumulative_pnl=point.cumulative_pnl,
                    equity=point.equity,
                    drawdown=point.drawdown,
                )
                for point in curve
            ],
        )

    def risk(self, scope: Scope) -> RiskMetric:
        """Realized risk statistics for an account."""
        self._account(scope)
        trades = self.load_trades(scope)

        closed = [trade for trade in trades if trade.is_closed]
        with_risk = [
            trade
            for trade in closed
            if trade.initial_risk_amount is not None
        ]
        with_r = [
            trade for trade in closed if trade.realized_r_multiple is not None
        ]
        with_rr = [
            trade
            for trade in closed
            if trade.planned_reward_risk_ratio is not None
        ]
        with_risk_pct = [
            trade for trade in closed if trade.risk_percentage is not None
        ]

        total_risk = sum(
            (trade.initial_risk_amount for trade in with_risk), ZERO
        )
        r_values = [trade.realized_r_multiple for trade in with_r]
        rr_values = [trade.planned_reward_risk_ratio for trade in with_rr]

        open_positions = [trade for trade in trades if trade.status == "open"]

        return RiskMetric(
            account_id=scope.account_id,
            trades_with_risk=len(with_risk),
            total_initial_risk=total_risk,
            average_initial_risk=ratio(total_risk, Decimal(len(with_risk)))
            if with_risk
            else None,
            average_risk_percentage=ratio(
                sum(
                    (trade.risk_percentage for trade in with_risk_pct),
                    ZERO,
                ),
                Decimal(len(with_risk_pct)),
            )
            if with_risk_pct
            else None,
            total_realized_r=sum(r_values, ZERO) if r_values else None,
            average_realized_r=ratio(
                sum(r_values, ZERO), Decimal(len(r_values))
            )
            if r_values
            else None,
            best_r_multiple=max(r_values) if r_values else None,
            worst_r_multiple=min(r_values) if r_values else None,
            risk_reward_violations=sum(
                1 for value in rr_values if value < Decimal("1")
            ),
            average_planned_reward_risk=ratio(
                sum(rr_values, ZERO), Decimal(len(rr_values))
            )
            if rr_values
            else None,
            open_positions=len(open_positions),
            open_positions_with_risk=sum(
                1 for trade in open_positions
                if trade.initial_risk_amount is not None
            ),
        )

    def rule_violations(self, scope: Scope) -> RuleViolationReport:
        """Rule-violation statistics from journal entries."""
        self._account(scope)
        trades = self.load_trades(scope)

        entries = [
            trade.journal_entry
            for trade in trades
            if trade.journal_entry is not None
        ]

        counts: dict[str, int] = {}
        trades_with_violations = 0

        for entry in entries:
            violations = entry.rule_violations
            if not isinstance(violations, list):
                violations = []
            if violations:
                trades_with_violations += 1
            for rule in violations:
                rule_key = str(rule).strip()
                if rule_key:
                    counts[rule_key] = counts.get(rule_key, 0) + 1

        total_violations = sum(counts.values())
        rate = percentage(
            Decimal(trades_with_violations), Decimal(len(entries))
        )

        ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))

        return RuleViolationReport(
            account_id=scope.account_id,
            journal_entries=len(entries),
            trades_with_violations=trades_with_violations,
            violation_rate=rate,
            total_violations=total_violations,
            most_common_rule=ordered[0][0] if ordered else None,
            violations=[
                RuleViolationStat(rule=rule, count=count, trades=count)
                for rule, count in ordered
            ],
        )

    # --- helpers --------------------------------------------------------

    def _starting_balance(self, scope: Scope) -> Decimal:
        account = self._account(scope)
        return (
            account.initial_balance
            if account.initial_balance is not None
            else ZERO
        )


def _period(row: TradeRow, pattern: str) -> str:
    """Group key for a row based on its exit time."""
    if row.exit_time is None:
        return "unknown"
    return row.exit_time.strftime(pattern)


def _group_key(field: str) -> Callable[[Trade], str]:
    """Build the grouping function for a supported field."""
    if field == "symbol":
        return lambda trade: trade.symbol or "(none)"
    if field == "strategy":
        return lambda trade: trade.strategy_name or "(none)"
    if field == "setup":
        return lambda trade: trade.setup_name or "(none)"
    if field == "session":
        return lambda trade: trade.session or "(none)"
    if field == "direction":
        return lambda trade: trade.direction
    if field == "weekday":
        return lambda trade: (
            trade.entry_time.strftime("%A")
            if trade.entry_time is not None
            else "unknown"
        )
    raise ValueError(f"Unsupported grouping field: {field}")
