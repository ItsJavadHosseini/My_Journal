"""Public entry points of the pure P1 ingest pipeline.

No database, no ORM, no HTTP. The result is an immutable ``ImportDraft``.
"""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.intake import CapturedFile, capture
from trading_journal.ingest.mapping import map_deals, map_positions
from trading_journal.ingest.models import (
    FileInfo,
    ImportDraft,
    VolumeProfile,
)
from trading_journal.ingest.parsers import parse_grid
from trading_journal.ingest.reconcile import reconcile
from trading_journal.ingest.structure import (
    build_report,
    parse_balance,
    parse_results,
)
from trading_journal.ingest.validate import validate_deals, validate_positions

__all__ = [
    "IngestError",
    "VolumeProfile",
    "analyse_bytes",
    "analyse_captured",
    "analyse_path",
]


def analyse_bytes(
    data: bytes,
    file_name: str,
    account_id: UUID,
    *,
    volume_profile: VolumeProfile | None = None,
    profit_convention: str | None = None,
    sheet_name: str | None = None,
) -> ImportDraft:
    """Analyse an uploaded file. Never writes anything."""
    captured = capture(data, file_name)
    return analyse_captured(
        captured,
        account_id,
        volume_profile=volume_profile,
        profit_convention=profit_convention,
        sheet_name=sheet_name,
    )


def analyse_path(
    path: str | Path,
    account_id: UUID,
    *,
    volume_profile: VolumeProfile | None = None,
    profit_convention: str | None = None,
    sheet_name: str | None = None,
) -> ImportDraft:
    source = Path(path)
    return analyse_bytes(
        source.read_bytes(),
        source.name,
        account_id,
        volume_profile=volume_profile,
        profit_convention=profit_convention,
        sheet_name=sheet_name,
    )


def analyse_captured(
    captured: CapturedFile,
    account_id: UUID,
    *,
    volume_profile: VolumeProfile | None = None,
    profit_convention: str | None = None,
    sheet_name: str | None = None,
) -> ImportDraft:
    grid = parse_grid(captured, sheet_name=sheet_name)

    report = build_report(
        FileInfo(
            name=captured.name,
            sha256=captured.sha256,
            size=captured.size,
            format=captured.format,
            encoding=captured.encoding,
        ),
        grid,
    )

    positions = map_positions(report.positions)
    deals = map_deals(report.deals) if report.deals is not None else None

    issues = validate_positions(positions)
    if deals is not None:
        issues.extend(validate_deals(deals))

    outcome = reconcile(
        report,
        positions,
        deals,
        account_id=account_id,
        volume_profile=volume_profile,
        profit_convention_override=profit_convention,
    )

    all_issues = tuple(issues) + outcome.issues
    blocking = sum(1 for issue in all_issues if issue.severity == "blocking")
    warnings = sum(1 for issue in all_issues if issue.severity == "warning")

    counts = {
        "positions_read": len(positions),
        "deals_read": len(deals or ()),
        "orders_read": report.orders_count,
        "non_trade_cash_rows": len(outcome.excluded_cash_flows),
        "hidden_cells": grid.hidden_cells,
        "trades_ready": 0
        if blocking
        else sum(1 for trade in outcome.trades if trade.writable),
        "blocking_issues": blocking,
        "warnings": warnings,
    }

    return ImportDraft(
        file=report.file,
        report_generated_at=report.generated_at,
        report_account_login=report.account_login,
        report_account_meta=dict(report.account_meta),
        results=parse_results(report),
        balance=parse_balance(report),
        trades=outcome.trades,
        issues=all_issues,
        excluded_cash_flows=outcome.excluded_cash_flows,
        allocation=outcome.allocation,
        reconciliation_status=outcome.reconciliation_status,
        counts=counts,
        checks=outcome.checks,
    )
