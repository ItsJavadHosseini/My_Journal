"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from trading_journal import __version__
from trading_journal.db.session import get_session

router = APIRouter(tags=["system"])


@router.get(
    "/health",
    summary="Health check",
    description="Verifies that the API process and the database are reachable.",
)
def health(session: Session = Depends(get_session)) -> dict[str, str]:
    """Liveness/readiness probe."""
    session.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "database": "ok",
        "version": __version__,
    }
