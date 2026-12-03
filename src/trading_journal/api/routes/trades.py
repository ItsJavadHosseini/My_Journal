"""Trade endpoints."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from trading_journal.api.deps import get_settings, get_trade_service
from trading_journal.core.config import Settings
from trading_journal.schemas.common import Page, build_page
from trading_journal.schemas.trade import (
    TradeClose,
    TradeCreate,
    TradeRead,
    TradeUpdate,
)
from trading_journal.services.trade_service import TradeFilters, TradeService

router = APIRouter(prefix="/trades", tags=["trades"])


@router.post("", response_model=TradeRead, status_code=201)
def create_trade(
    payload: TradeCreate,
    service: TradeService = Depends(get_trade_service),
) -> TradeRead:
    """Create a trade (closed trades may be recorded directly)."""
    return service.create(payload)


@router.get("", response_model=Page[TradeRead])
def list_trades(
    account_id: UUID | None = Query(None),
    symbol: str | None = Query(None, description="Exact symbol, any case"),
    direction: str | None = Query(None, description="BUY or SELL"),
    status: str | None = Query(
        None, description="planned | open | closed | cancelled"
    ),
    strategy_name: str | None = Query(None),
    setup_name: str | None = Query(None),
    session: str | None = Query(None, description="Trading session name"),
    market: str | None = Query(None),
    plan_id: UUID | None = Query(None),
    tag: str | None = Query(None, description="Tag name (case-insensitive)"),
    start_date: str | None = Query(
        None,
        description="Inclusive entry-time lower bound (YYYY-MM-DD or ISO)",
    ),
    end_date: str | None = Query(
        None,
        description="Exclusive entry-time upper bound (YYYY-MM-DD or ISO)",
    ),
    profitable: bool | None = Query(
        None, description="true = wins only, false = losses only"
    ),
    rule_violation: bool | None = Query(
        None, description="Filter on journal rule violations"
    ),
    min_net_pnl: Decimal | None = Query(None),
    max_net_pnl: Decimal | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1),
    service: TradeService = Depends(get_trade_service),
    settings: Settings = Depends(get_settings),
) -> Page[TradeRead]:
    """List trades with filters and pagination."""
    size = min(page_size, settings.max_page_size)

    filters = TradeFilters(
        account_id=account_id,
        symbol=symbol,
        direction=direction,
        status=status,
        strategy_name=strategy_name,
        setup_name=setup_name,
        session=session,
        market=market,
        plan_id=plan_id,
        tag=tag,
        start=start_date,
        end=end_date,
        profitable=profitable,
        rule_violation=rule_violation,
        min_net_pnl=min_net_pnl,
        max_net_pnl=max_net_pnl,
        page=page,
        page_size=size,
    )

    items, total = service.list(filters)
    return build_page(items, total, page, size)


@router.get("/{trade_id}", response_model=TradeRead)
def get_trade(
    trade_id: UUID,
    service: TradeService = Depends(get_trade_service),
) -> TradeRead:
    """Retrieve one trade."""
    return service.get(trade_id)


@router.patch("/{trade_id}", response_model=TradeRead)
def update_trade(
    trade_id: UUID,
    payload: TradeUpdate,
    service: TradeService = Depends(get_trade_service),
) -> TradeRead:
    """Partially update a trade (status changes: planned -> open only)."""
    return service.update(trade_id, payload)


@router.post("/{trade_id}/close", response_model=TradeRead)
def close_trade(
    trade_id: UUID,
    payload: TradeClose,
    service: TradeService = Depends(get_trade_service),
) -> TradeRead:
    """Close an open trade with its exit data."""
    return service.close(trade_id, payload)


@router.post("/{trade_id}/cancel", response_model=TradeRead)
def cancel_trade(
    trade_id: UUID,
    reason: str | None = Query(None, max_length=500),
    service: TradeService = Depends(get_trade_service),
) -> TradeRead:
    """Cancel a planned or open trade."""
    return service.cancel(trade_id, reason)


@router.delete("/{trade_id}", status_code=204)
def delete_trade(
    trade_id: UUID,
    force: bool = Query(
        False,
        description="Required to delete an open or closed trade",
    ),
    service: TradeService = Depends(get_trade_service),
) -> Response:
    """Delete a trade (open/closed trades require force=true)."""
    service.delete(trade_id, force=force)
    return Response(status_code=204)
