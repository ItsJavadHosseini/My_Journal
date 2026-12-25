"""Format-specific parsers. They return cells, never domain objects."""

from __future__ import annotations

from trading_journal.ingest.intake import CapturedFile
from trading_journal.ingest.models import RawGrid
from trading_journal.ingest.parsers.html import parse_html
from trading_journal.ingest.parsers.xlsx import parse_xlsx


def parse_grid(captured: CapturedFile, *, sheet_name: str | None = None) -> RawGrid:
    if captured.format == "mt5_html":
        return parse_html(captured.data)
    if captured.format == "mt5_xlsx":
        return parse_xlsx(captured.data, sheet_name=sheet_name)
    raise ValueError(f"Unsupported captured format: {captured.format!r}")


__all__ = ["parse_grid", "parse_html", "parse_xlsx"]
