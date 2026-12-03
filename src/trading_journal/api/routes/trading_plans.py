"""Trading plan endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from trading_journal.api.deps import get_plan_service
from trading_journal.schemas.trading_plan import (
    TradingPlanCreate,
    TradingPlanRead,
    TradingPlanUpdate,
)
from trading_journal.services.planning_services import TradingPlanService

router = APIRouter(prefix="/trading-plans", tags=["trading-plans"])


@router.post("", response_model=TradingPlanRead, status_code=201)
def create_plan(
    payload: TradingPlanCreate,
    service: TradingPlanService = Depends(get_plan_service),
) -> TradingPlanRead:
    """Create a trading plan."""
    return service.create(payload)


@router.get("", response_model=list[TradingPlanRead])
def list_plans(
    active_only: bool = Query(False),
    service: TradingPlanService = Depends(get_plan_service),
) -> list[TradingPlanRead]:
    """List trading plans."""
    return service.list(active_only=active_only)


@router.get("/{plan_id}", response_model=TradingPlanRead)
def get_plan(
    plan_id: UUID,
    service: TradingPlanService = Depends(get_plan_service),
) -> TradingPlanRead:
    """Retrieve one trading plan."""
    return service.get(plan_id)


@router.patch("/{plan_id}", response_model=TradingPlanRead)
def update_plan(
    plan_id: UUID,
    payload: TradingPlanUpdate,
    service: TradingPlanService = Depends(get_plan_service),
) -> TradingPlanRead:
    """Partially update a trading plan."""
    return service.update(plan_id, payload)


@router.delete("/{plan_id}", status_code=204)
def delete_plan(
    plan_id: UUID,
    service: TradingPlanService = Depends(get_plan_service),
) -> Response:
    """Delete a plan; trades that referenced it keep their history."""
    service.delete(plan_id)
    return Response(status_code=204)
