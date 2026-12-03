"""CSV import and export endpoints.

This router is registered before ``/trades/{trade_id}`` so that the
literal ``/trades/export`` path is never swallowed by the parameterized
route.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response

from trading_journal.api.deps import get_csv_service, get_settings
from trading_journal.core.config import Settings
from trading_journal.core.errors import PayloadTooLargeError
from trading_journal.schemas.risk import CsvImportResponse, CsvPreviewResponse
from trading_journal.services.csv_service import CsvService

router = APIRouter(prefix="/trades", tags=["csv"])


async def _read_upload(file: UploadFile, limit: int) -> bytes:
    """Read at most ``limit + 1`` bytes so oversized uploads are rejected
    without buffering the whole file."""
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLargeError(
            f"Uploaded file exceeds the {limit} byte limit.",
            details={"limit": limit},
        )
    return data


@router.post(
    "/import/preview",
    response_model=CsvPreviewResponse,
    summary="Validate a CSV import without writing",
)
async def preview_import(
    file: UploadFile = File(..., description="CSV file to validate"),
    account_id: UUID | None = Query(
        None,
        description="Account for every row (otherwise an account_id "
        "column is required)",
    ),
    service: CsvService = Depends(get_csv_service),
    settings: Settings = Depends(get_settings),
) -> CsvPreviewResponse:
    """Parse and validate a CSV file; nothing is written."""
    data = await _read_upload(file, settings.max_csv_upload_bytes)
    return service.preview(data, file.filename or "upload.csv", account_id)


@router.post(
    "/import",
    response_model=CsvImportResponse,
    summary="Import a CSV file",
)
async def import_csv(
    file: UploadFile = File(..., description="CSV file to import"),
    account_id: UUID | None = Query(None),
    dedupe_strategy: str = Query(
        "skip",
        pattern="^(skip|replace|error)$",
        description="How to handle rows that already exist",
    ),
    skip_invalid: bool = Query(
        False,
        description="Import valid rows even when some rows are invalid",
    ),
    service: CsvService = Depends(get_csv_service),
    settings: Settings = Depends(get_settings),
) -> CsvImportResponse:
    """Validate and store a CSV file in a single transaction."""
    data = await _read_upload(file, settings.max_csv_upload_bytes)
    return service.import_file(
        data,
        file.filename or "upload.csv",
        account_id,
        dedupe_strategy=dedupe_strategy,
        skip_invalid=skip_invalid,
    )


@router.get(
    "/export",
    summary="Export trades as CSV",
    response_class=Response,
)
def export_trades(
    account_id: UUID | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    service: CsvService = Depends(get_csv_service),
) -> Response:
    """Download trades using the documented stable column format."""
    content = service.export(
        account_id=account_id, start=start_date, end=end_date
    )
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="trades.csv"',
        },
    )
