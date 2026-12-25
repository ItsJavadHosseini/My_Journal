"""XLSX report parser: returns a raw cell grid, nothing more."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from io import BytesIO
from typing import Any, Sequence

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.models import GridRow, RawGrid


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, bool):
        return str(value)
    return str(value).strip()


def _materialize(worksheet: Any) -> list[tuple[str, ...]]:
    return [
        tuple(_cell_text(cell) for cell in row)
        for row in worksheet.iter_rows(values_only=True)
    ]


def _has_positions_title(rows: Sequence[Sequence[str]]) -> bool:
    for row in rows:
        non_empty = [cell for cell in row if cell.strip()]
        if len(non_empty) == 1 and non_empty[0].strip().lower() == "positions":
            return True
    return False


def _select_worksheet(
    workbook: Any,
    sheet_name: str | None,
) -> tuple[Any, list[tuple[str, ...]]]:
    if sheet_name is not None:
        if sheet_name not in workbook.sheetnames:
            raise IngestError(
                "missing_section",
                f"Worksheet {sheet_name!r} was not found.",
                details={"available": list(workbook.sheetnames)},
            )
        worksheet = workbook[sheet_name]
        rows = _materialize(worksheet)
        if not _has_positions_title(rows):
            raise IngestError(
                "missing_section",
                f"Worksheet {sheet_name!r} has no 'Positions' section.",
            )
        return worksheet, rows

    matching: list[tuple[Any, list[tuple[str, ...]]]] = []
    for worksheet in workbook.worksheets:
        rows = _materialize(worksheet)
        if _has_positions_title(rows):
            matching.append((worksheet, rows))

    if not matching:
        raise IngestError(
            "missing_section",
            "No worksheet contains a 'Positions' section.",
            details={"available": list(workbook.sheetnames)},
        )
    if len(matching) > 1:
        raise IngestError(
            "ambiguous_section",
            "Multiple worksheets contain a 'Positions' section; refusing "
            "to guess. Specify a sheet name explicitly.",
            details={
                "worksheets": [worksheet.title for worksheet, _ in matching]
            },
        )
    return matching[0]


def parse_xlsx(data: bytes, *, sheet_name: str | None = None) -> RawGrid:
    try:
        workbook = load_workbook(
            filename=BytesIO(data),
            read_only=True,
            data_only=True,
        )
    except (InvalidFileException, OSError, ValueError, KeyError) as exc:
        raise IngestError(
            "malformed_file",
            "The XLSX file could not be opened as a workbook.",
        ) from exc

    try:
        _worksheet, rows = _select_worksheet(workbook, sheet_name)
    finally:
        workbook.close()

    if not rows:
        raise IngestError("malformed_file", "The worksheet has no rows.")

    return RawGrid(
        rows=tuple(
            GridRow(number=index, cells=row)
            for index, row in enumerate(rows, start=1)
        ),
        hidden_cells=0,
    )
