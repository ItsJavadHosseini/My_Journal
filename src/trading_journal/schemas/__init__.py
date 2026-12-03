"""Pydantic request/response schemas for the Trading Journal API."""

from trading_journal.schemas.account import (
    AccountCreate,
    AccountRead,
    AccountStatsRead,
    AccountUpdate,
    BalanceSnapshotCreate,
    BalanceSnapshotRead,
    EquityCurveRead,
)
from trading_journal.schemas.analytics import (
    AnalyticsOverview,
    DrawdownReport,
    GroupStat,
    PeriodPnL,
    PnLSummary,
    RiskMetric,
    RuleViolationReport,
)
from trading_journal.schemas.common import APIModel, Money, Page, build_page
from trading_journal.schemas.risk import (
    CsvImportResponse,
    CsvPreviewResponse,
    RiskCheckRequest,
    RiskCheckResponse,
)
from trading_journal.schemas.trade import (
    TradeClose,
    TradeCreate,
    TradeRead,
    TradeUpdate,
)
from trading_journal.schemas.trading_plan import (
    JournalEntryCreate,
    JournalEntryRead,
    JournalEntryUpdate,
    TagRead,
    TradingPlanCreate,
    TradingPlanRead,
    TradingPlanUpdate,
)

__all__ = [
    "APIModel",
    "AccountCreate",
    "AccountRead",
    "AccountStatsRead",
    "AccountUpdate",
    "AnalyticsOverview",
    "BalanceSnapshotCreate",
    "BalanceSnapshotRead",
    "CsvImportResponse",
    "CsvPreviewResponse",
    "DrawdownReport",
    "EquityCurveRead",
    "GroupStat",
    "JournalEntryCreate",
    "JournalEntryRead",
    "JournalEntryUpdate",
    "Money",
    "Page",
    "PeriodPnL",
    "PnLSummary",
    "RiskCheckRequest",
    "RiskCheckResponse",
    "RiskMetric",
    "RuleViolationReport",
    "TagRead",
    "TradeClose",
    "TradeCreate",
    "TradeRead",
    "TradeUpdate",
    "TradingPlanCreate",
    "TradingPlanRead",
    "TradingPlanUpdate",
    "build_page",
]
