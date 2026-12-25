"""Pure, database-free ingest pipeline (P1, design Revision 19).

Usage::

    from trading_journal.ingest import analyse_path, VolumeProfile

    draft = analyse_path(path, account_id)

Nothing here imports SQLAlchemy, the ORM or FastAPI, and nothing
writes to the database.
"""

from __future__ import annotations

from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.models import (
    AllocationSummary,
    CanonicalTrade,
    Direction,
    ImportDraft,
    Issue,
    ProfitConvention,
    ReconciliationState,
    Status,
    TimeBasis,
    VolumeBasis,
    VolumeProfile,
)
from trading_journal.ingest.pipeline import (
    analyse_bytes,
    analyse_captured,
    analyse_path,
)

__all__ = [
    "AllocationSummary",
    "CanonicalTrade",
    "Direction",
    "ImportDraft",
    "IngestError",
    "Issue",
    "ProfitConvention",
    "ReconciliationState",
    "Status",
    "TimeBasis",
    "VolumeBasis",
    "VolumeProfile",
    "analyse_bytes",
    "analyse_captured",
    "analyse_path",
]
