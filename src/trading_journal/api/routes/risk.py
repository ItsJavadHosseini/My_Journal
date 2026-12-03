"""Pre-trade risk validation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from trading_journal.api.deps import get_risk_service
from trading_journal.schemas.risk import RiskCheckRequest, RiskCheckResponse
from trading_journal.services.risk_service import RiskService

router = APIRouter(prefix="/risk", tags=["risk"])


@router.post("/check", response_model=RiskCheckResponse)
def check_risk(
    payload: RiskCheckRequest,
    service: RiskService = Depends(get_risk_service),
) -> RiskCheckResponse:
    """Check a proposed trade against account and plan limits.

    Returns hard violations separately from warnings about missing
    information. Nothing is stored and no order is ever placed.
    """
    return service.check(payload)
