"""Journal entry endpoints (qualitative notes per trade)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from trading_journal.api.deps import get_journal_service
from trading_journal.schemas.trading_plan import (
    JournalEntryCreate,
    JournalEntryRead,
    JournalEntryUpdate,
)
from trading_journal.services.planning_services import JournalService

router = APIRouter(prefix="/journal", tags=["journal"])


@router.post("", response_model=JournalEntryRead, status_code=201)
def create_entry(
    payload: JournalEntryCreate,
    service: JournalService = Depends(get_journal_service),
) -> JournalEntryRead:
    """Record journal notes for a trade (one entry per trade)."""
    return service.create(payload)


@router.get("", response_model=list[JournalEntryRead])
def list_entries(
    trade_id: UUID | None = Query(None, description="Filter by trade"),
    service: JournalService = Depends(get_journal_service),
) -> list[JournalEntryRead]:
    """List journal entries, optionally for one trade."""
    return service.list(trade_id)


@router.get("/{entry_id}", response_model=JournalEntryRead)
def get_entry(
    entry_id: UUID,
    service: JournalService = Depends(get_journal_service),
) -> JournalEntryRead:
    """Retrieve one journal entry."""
    return service.get(entry_id)


@router.patch("/{entry_id}", response_model=JournalEntryRead)
def update_entry(
    entry_id: UUID,
    payload: JournalEntryUpdate,
    service: JournalService = Depends(get_journal_service),
) -> JournalEntryRead:
    """Partially update a journal entry."""
    return service.update(entry_id, payload)


@router.delete("/{entry_id}", status_code=204)
def delete_entry(
    entry_id: UUID,
    service: JournalService = Depends(get_journal_service),
) -> Response:
    """Delete a journal entry."""
    service.delete(entry_id)
    return Response(status_code=204)
