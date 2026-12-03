"""Account endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from trading_journal.api.deps import get_account_service
from trading_journal.schemas.account import (
    AccountCreate,
    AccountRead,
    AccountStatsRead,
    AccountUpdate,
    BalanceSnapshotCreate,
    BalanceSnapshotRead,
    EquityCurveRead,
)
from trading_journal.services.account_service import AccountService
from trading_journal.utils.dates import parse_start_end

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.post("", response_model=AccountRead, status_code=201)
def create_account(
    payload: AccountCreate,
    service: AccountService = Depends(get_account_service),
) -> AccountRead:
    """Create a trading account."""
    return service.create(payload)


@router.get("", response_model=list[AccountRead])
def list_accounts(
    service: AccountService = Depends(get_account_service),
) -> list[AccountRead]:
    """List all accounts with their derived balances."""
    return service.list()


@router.get("/{account_id}", response_model=AccountRead)
def get_account(
    account_id: UUID,
    service: AccountService = Depends(get_account_service),
) -> AccountRead:
    """Retrieve one account."""
    return service.get(account_id)


@router.patch("/{account_id}", response_model=AccountRead)
def update_account(
    account_id: UUID,
    payload: AccountUpdate,
    service: AccountService = Depends(get_account_service),
) -> AccountRead:
    """Update account configuration (history is never rewritten)."""
    return service.update(account_id, payload)


@router.get("/{account_id}/stats", response_model=AccountStatsRead)
def account_stats(
    account_id: UUID,
    start_date: str | None = Query(
        None, description="Inclusive lower bound (YYYY-MM-DD or ISO datetime)"
    ),
    end_date: str | None = Query(
        None, description="Exclusive upper bound (YYYY-MM-DD or ISO datetime)"
    ),
    service: AccountService = Depends(get_account_service),
) -> AccountStatsRead:
    """Aggregate statistics for one account."""
    start, end = parse_start_end(start_date, end_date)
    return service.stats(account_id, start, end)


@router.get("/{account_id}/equity-curve", response_model=EquityCurveRead)
def equity_curve(
    account_id: UUID,
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    source: str = Query(
        "realized",
        pattern="^(realized|snapshots)$",
        description=(
            "'realized' derives the curve from closed trades; "
            "'snapshots' returns explicitly recorded balance points."
        ),
    ),
    service: AccountService = Depends(get_account_service),
) -> EquityCurveRead:
    """Equity/balance history for an account."""
    start, end = parse_start_end(start_date, end_date)
    return service.equity_curve(account_id, start, end, source)


@router.post(
    "/{account_id}/snapshots",
    response_model=BalanceSnapshotRead,
    status_code=201,
)
def create_snapshot(
    account_id: UUID,
    payload: BalanceSnapshotCreate,
    service: AccountService = Depends(get_account_service),
) -> BalanceSnapshotRead:
    """Record an observed balance/equity point."""
    return service.add_snapshot(account_id, payload)


@router.get(
    "/{account_id}/snapshots", response_model=list[BalanceSnapshotRead]
)
def list_snapshots(
    account_id: UUID,
    service: AccountService = Depends(get_account_service),
) -> list[BalanceSnapshotRead]:
    """All recorded snapshots for an account."""
    return service.list_snapshots(account_id)
