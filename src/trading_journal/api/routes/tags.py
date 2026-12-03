"""Tag listing endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from trading_journal.api.deps import get_tag_service
from trading_journal.schemas.trading_plan import TagRead
from trading_journal.services.planning_services import TagService

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=list[TagRead])
def list_tags(
    kind: str | None = Query(
        None,
        pattern="^(setup|strategy|session|market_condition|mistake|custom)$",
        description="Filter by classification kind",
    ),
    service: TagService = Depends(get_tag_service),
) -> list[TagRead]:
    """List tags with the number of trades using each one."""
    return service.list(kind)
