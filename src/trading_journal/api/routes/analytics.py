"""Analytics endpoints.

Every route takes ``account_id`` plus an optional UTC date range and
delegates to :class:`AnalyticsService` - no calculations happen here.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from trading_journal.api.deps import get_analytics_service
from trading_journal.schemas.analytics import (
    AnalyticsOverview,
    DrawdownReport,
    GroupStat,
    PeriodPnL,
    PnLSummary,
    RiskMetric,
    RuleViolationReport,
)
from trading_journal.services.analytics_service import (
    AnalyticsService,
    Scope,
)
from trading_journal.utils.dates import parse_start_end

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _scope(
    account_id: UUID = Query(
        ..., description="Account to analyze (required)"
    ),
    start_date: str | None = Query(
        None,
        description=(
            "Inclusive lower bound (YYYY-MM-DD or ISO datetime). Closed "
            "trades are matched on exit time; trades without an exit on "
            "entry time."
        ),
    ),
    end_date: str | None = Query(
        None, description="Exclusive upper bound (YYYY-MM-DD or ISO datetime)"
    ),
) -> Scope:
    """Shared query parameters for every analytics route."""
    start, end = parse_start_end(start_date, end_date)
    return Scope(account_id=account_id, start=start, end=end)


@router.get("/overview", response_model=AnalyticsOverview)
def overview(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> AnalyticsOverview:
    """Headline performance metrics for an account."""
    return service.overview(scope)


@router.get("/pnl", response_model=PnLSummary)
def pnl(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> PnLSummary:
    """Net/gross P&L with cost breakdown."""
    return service.pnl(scope)


@router.get("/daily", response_model=list[PeriodPnL])
def daily(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> list[PeriodPnL]:
    """Daily net P&L with cumulative totals."""
    return service.daily(scope)


@router.get("/monthly", response_model=list[PeriodPnL])
def monthly(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> list[PeriodPnL]:
    """Monthly net P&L with cumulative totals."""
    return service.monthly(scope)


@router.get("/by-symbol", response_model=list[GroupStat])
def by_symbol(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> list[GroupStat]:
    """Performance grouped by symbol."""
    return service.grouped(scope, "symbol")


@router.get("/by-strategy", response_model=list[GroupStat])
def by_strategy(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> list[GroupStat]:
    """Performance grouped by strategy."""
    return service.grouped(scope, "strategy")


@router.get("/by-setup", response_model=list[GroupStat])
def by_setup(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> list[GroupStat]:
    """Performance grouped by setup."""
    return service.grouped(scope, "setup")


@router.get("/by-session", response_model=list[GroupStat])
def by_session(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> list[GroupStat]:
    """Performance grouped by trading session."""
    return service.grouped(scope, "session")


@router.get("/by-direction", response_model=list[GroupStat])
def by_direction(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> list[GroupStat]:
    """Performance grouped by direction."""
    return service.grouped(scope, "direction")


@router.get("/by-weekday", response_model=list[GroupStat])
def by_weekday(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> list[GroupStat]:
    """Performance grouped by weekday of entry."""
    return service.grouped(scope, "weekday")


@router.get("/drawdown", response_model=DrawdownReport)
def drawdown(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> DrawdownReport:
    """Drawdown of the realized equity curve."""
    return service.drawdown(scope)


@router.get("/risk", response_model=RiskMetric)
def risk(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> RiskMetric:
    """Realized risk statistics."""
    return service.risk(scope)


@router.get("/rule-violations", response_model=RuleViolationReport)
def rule_violations(
    scope: Scope = Depends(_scope),
    service: AnalyticsService = Depends(get_analytics_service),
) -> RuleViolationReport:
    """Rule-violation statistics from journal entries."""
    return service.rule_violations(scope)
