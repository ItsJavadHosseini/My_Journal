"""Record validation shared by every format.

Design Revision 19, sections 2 (RecordValidator) and 8.2. Structural
coercion errors are raised by ``mapping``; this module owns cross-record
rules that need the whole file.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Sequence

from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.models import Issue, ParsedDeal, ParsedPosition


def validate_positions(positions: Sequence[ParsedPosition]) -> list[Issue]:
    """Reject duplicate identities and report impossible lifetimes."""
    issues: list[Issue] = []

    by_ticket: dict[str, list[int]] = defaultdict(list)
    for position in positions:
        by_ticket[position.ticket].append(position.source_row)

    duplicates = {
        ticket: rows for ticket, rows in by_ticket.items() if len(rows) > 1
    }
    if duplicates:
        raise IngestError(
            "duplicate_in_file",
            "The file contains more than one position with the same ticket.",
            details={
                "duplicates": [
                    {"position_ticket": ticket, "source_rows": rows}
                    for ticket, rows in sorted(duplicates.items())
                ]
            },
        )

    for position in positions:
        if (
            position.exit_time is not None
            and position.exit_time < position.entry_time
        ):
            issues.append(
                Issue(
                    code="exit_before_entry",
                    severity="warning",
                    message=(
                        f"Position {position.ticket}: exit time precedes "
                        "entry time."
                    ),
                    rule="validation",
                    source_row=position.source_row,
                    details={"position_ticket": position.ticket},
                )
            )
    return issues


def validate_deals(deals: Sequence[ParsedDeal]) -> list[Issue]:
    """Reject duplicate deal identifiers inside one file."""
    issues: list[Issue] = []

    by_id: dict[str, list[int]] = defaultdict(list)
    for deal in deals:
        by_id[deal.deal_id].append(deal.source_row)

    duplicates = {
        deal_id: rows for deal_id, rows in by_id.items() if len(rows) > 1
    }
    if duplicates:
        raise IngestError(
            "duplicate_in_file",
            "The file contains more than one deal with the same identifier.",
            details={
                "duplicates": [
                    {"deal_id": deal_id, "source_rows": rows}
                    for deal_id, rows in sorted(duplicates.items())
                ]
            },
        )
    return issues
