"""FastAPI dependency wiring.

Each provider opens no resources of its own: it wraps the request-scoped
``Session`` from :func:`trading_journal.db.session.get_session`, so a
route only declares the service it needs and transaction handling stays
in one place.
"""

from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from trading_journal.core.config import Settings, get_settings
from trading_journal.db.session import get_session
from trading_journal.services.account_service import AccountService
from trading_journal.services.analytics_service import AnalyticsService
from trading_journal.services.csv_service import CsvService
from trading_journal.services.planning_services import (
    JournalService,
    TagService,
    TradingPlanService,
)
from trading_journal.services.risk_service import RiskService
from trading_journal.services.trade_service import TradeService

__all__ = [
    "Settings",
    "get_account_service",
    "get_analytics_service",
    "get_csv_service",
    "get_journal_service",
    "get_plan_service",
    "get_risk_service",
    "get_session",
    "get_settings",
    "get_tag_service",
    "get_trade_service",
]


def get_account_service(session: Session = Depends(get_session)) -> AccountService:
    """Account service bound to the request session."""
    return AccountService(session)


def get_trade_service(session: Session = Depends(get_session)) -> TradeService:
    """Trade service bound to the request session."""
    return TradeService(session)


def get_analytics_service(
    session: Session = Depends(get_session),
) -> AnalyticsService:
    """Analytics service bound to the request session."""
    return AnalyticsService(session)


def get_risk_service(session: Session = Depends(get_session)) -> RiskService:
    """Risk service bound to the request session."""
    return RiskService(session)


def get_csv_service(session: Session = Depends(get_session)) -> CsvService:
    """CSV import/export service bound to the request session."""
    return CsvService(session)


def get_plan_service(
    session: Session = Depends(get_session),
) -> TradingPlanService:
    """Trading plan service bound to the request session."""
    return TradingPlanService(session)


def get_journal_service(
    session: Session = Depends(get_session),
) -> JournalService:
    """Journal entry service bound to the request session."""
    return JournalService(session)


def get_tag_service(session: Session = Depends(get_session)) -> TagService:
    """Tag service bound to the request session."""
    return TagService(session)
