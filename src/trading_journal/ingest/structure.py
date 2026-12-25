"""Shared section discovery for the two MT5 report shapes.

Both HTMl and XLSX exports are one flat grid: a metadata block, then
``Positions``/``Orders``/``Deals`` sections, a balance footer and a
``Results`` block. Parsers only produce the grid; this module owns the
section boundaries, so the two formats share one implementation.

Design Revision 19, sections 2 and 3.3.
"""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Any, Iterator

from trading_journal.ingest.coerce import (
    normalize_text,
    parse_decimal,
    parse_optional_decimal,
    parse_timestamp,
)
from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.models import (
    FileInfo,
    GridRow,
    ParsedBalance,
    ParsedReport,
    ParsedResults,
    RawGrid,
    RawSection,
)

SECTION_NAMES = frozenset(
    {
        "positions",
        "orders",
        "deals",
        "results",
        "history",
        "open positions",
        "closed positions",
    }
)

_DATA_SECTIONS = frozenset({"positions", "orders", "deals"})

_FOOTER_PREFIXES = (
    "balance:",
    "equity:",
    "credit facility:",
    "floating p/l:",
    "margin:",
    "free margin:",
)

_BALANCE_KEYS = {
    "balance": "balance",
    "creditfacility": "credit",
    "floatingpl": "floating_pl",
    "equity": "equity",
    "margin": "margin",
    "freemargin": "free_margin",
    "marginlevel": "margin_level",
}

_MONEY_RESULT_KEYS = {
    "totalnetprofit": "total_net_profit",
    "grossprofit": "gross_profit",
    "grossloss": "gross_loss",
    "largestprofittrade": "largest_profit_trade",
    "largestlosstrade": "largest_loss_trade",
    "averageprofittrade": "average_profit_trade",
    "averagelosstrade": "average_loss_trade",
}

_RATIO_RESULT_KEYS = {
    "profitfactor": "profit_factor",
    "expectedpayoff": "expected_payoff",
}

_COUNT_RESULT_KEYS = {
    "totaltrades": "total_trades",
    "shorttrades": "short_trades",
    "longtrades": "long_trades",
    "profittrades": "profit_trades",
    "losstrades": "loss_trades",
    "maximumconsecutivewins": "max_consecutive_wins",
    "maximumconsecutivelosses": "max_consecutive_losses",
}

_COUNT_WITH_PERCENT = re.compile(
    r"^\s*(-?[\d.,\s\u00a0\u202f]+?)\s*(?:\(([^)]*)\))?\s*$"
)


def _normalize(value: Any) -> str:
    return re.sub(r"\s+", " ", normalize_text(value).lower()).strip()


def _label_key(value: str) -> str:
    """Label without a trailing colon, parentheticals or punctuation."""
    base = re.sub(r"\(.*?\)", " ", value)
    base = base.rstrip(":").strip().lower()
    return re.sub(r"[^a-z0-9]", "", base)


def section_name(row: GridRow) -> str | None:
    """Return a section title when the row is exactly one title cell."""
    non_empty = [cell for cell in row.cells if normalize_text(cell)]
    if len(non_empty) != 1:
        return None
    name = _normalize(non_empty[0])
    return name if name in SECTION_NAMES else None


def _is_footer(cells: tuple[str, ...]) -> bool:
    for cell in cells:
        text = _normalize(cell)
        if text and any(text.startswith(p) for p in _FOOTER_PREFIXES):
            return True
    return False


def _is_blank(row: GridRow) -> bool:
    return not any(normalize_text(cell) for cell in row.cells)


def _pairs(cells: tuple[str, ...]) -> Iterator[tuple[str, str]]:
    """Yield ``(label, value)`` from a key/value row.

    A label is a cell ending with ``:``; its value is the next non-empty
    cell. This handles both the HTML three-column layout and the XLSX
    layout where values sit several columns to the right.
    """
    index = 0
    while index < len(cells):
        text = normalize_text(cells[index])
        if text.endswith(":"):
            for candidate in cells[index + 1 :]:
                value = normalize_text(candidate)
                if value:
                    yield text.rstrip(":").strip(), value
                    break
        index += 1


def build_report(file: FileInfo, grid: RawGrid) -> ParsedReport:
    """Slice a raw grid into sections and parse report-level values."""
    rows = list(grid.rows)

    title_rows: list[tuple[int, str]] = []
    for index, row in enumerate(rows):
        name = section_name(row)
        if name is not None:
            title_rows.append((index, name))

    positions_titles = [i for i, name in title_rows if name == "positions"]
    if not positions_titles:
        raise IngestError(
            "missing_section",
            "No 'Positions' section was found in the report.",
            details={"supported_sections": sorted(SECTION_NAMES)},
        )
    if len(positions_titles) > 1:
        raise IngestError(
            "ambiguous_section",
            "Multiple 'Positions' sections were found; refusing to guess.",
            details={"rows": positions_titles},
        )

    def slice_section(index: int, name: str) -> RawSection:
        start = index + 1
        end = len(rows)
        for other_index, _ in title_rows:
            if other_index > index:
                end = other_index
                break
        body = [row for row in rows[start:end] if not _is_blank(row)]
        if not body:
            raise IngestError(
                "missing_section",
                f"The '{name}' section is empty.",
                source_row=rows[index].number,
            )
        header_row = body[0]
        data_rows: list[GridRow] = []
        for row in body[1:]:
            first = normalize_text(row.cells[0]) if row.cells else ""
            if not first:
                # A totals row (Present in both sample formats).
                break
            if _is_footer(row.cells):
                break
            data_rows.append(row)
        return RawSection(
            name=name,
            title_row=rows[index].number,
            header_row=header_row.number,
            header=header_row.cells,
            rows=tuple(data_rows),
        )

    positions = slice_section(positions_titles[0], "positions")

    deals: RawSection | None = None
    deals_titles = [i for i, name in title_rows if name == "deals"]
    if len(deals_titles) > 1:
        raise IngestError(
            "ambiguous_section",
            "Multiple 'Deals' sections were found; refusing to guess.",
            details={"rows": deals_titles},
        )
    if deals_titles:
        deals = slice_section(deals_titles[0], "deals")

    orders_count = 0
    orders_titles = [i for i, name in title_rows if name == "orders"]
    if orders_titles:
        orders_count = len(slice_section(orders_titles[0], "orders").rows)

    results_titles = [i for i, name in title_rows if name == "results"]
    if len(results_titles) > 1:
        raise IngestError(
            "ambiguous_section",
            "Multiple 'Results' sections were found; refusing to guess.",
            details={"rows": results_titles},
        )

    metadata: dict[str, str] = {}
    first_title = title_rows[0][0] if title_rows else len(rows)
    for row in rows[:first_title]:
        for label, value in _pairs(row.cells):
            metadata[_normalize(label)] = value

    generated_at: datetime | None = None
    date_value = metadata.get("date")
    if date_value:
        generated_at, _ = parse_timestamp(
            date_value, field="report_generated_at", row=1
        )

    account_login, account_meta = _parse_account(metadata.get("account"))

    balance_raw: dict[str, str] = {}
    for row in rows:
        for label, value in _pairs(row.cells):
            key = _label_key(label)
            if key in _BALANCE_KEYS:
                balance_raw[_BALANCE_KEYS[key]] = value

    results_raw: dict[str, str] = {}
    if results_titles:
        start = results_titles[0] + 1
        end = len(rows)
        for other_index, _ in title_rows:
            if other_index > results_titles[0]:
                end = other_index
                break
        for row in rows[start:end]:
            for label, value in _pairs(row.cells):
                results_raw[_label_key(label)] = value

    return ParsedReport(
        file=file,
        generated_at=generated_at,
        account_login=account_login,
        account_meta=account_meta,
        positions=positions,
        deals=deals,
        results=results_raw,
        balance=balance_raw,
        orders_count=orders_count,
    )


def _parse_account(value: str | None) -> tuple[str | None, dict[str, str]]:
    if not value:
        return None, {}
    text = normalize_text(value)
    match = re.match(r"^(\d+)\s*\(([^)]*)\)", text)
    if not match:
        digits = re.match(r"^(\d+)", text)
        return (digits.group(1) if digits else text or None), {}

    login = match.group(1)
    parts = [part.strip() for part in match.group(2).split(",")]
    meta: dict[str, str] = {}
    for key, part in zip(("currency", "server", "type", "mode"), parts):
        if part:
            meta[key] = part
    return login, meta


def parse_results(report: ParsedReport) -> ParsedResults | None:
    """Canonicalise the Results block. ``None`` when the block is absent."""
    if not report.results:
        return None

    values: dict[str, Any] = {}
    row = report.positions.title_row

    for key, raw in report.results.items():
        if key in _MONEY_RESULT_KEYS:
            values[_MONEY_RESULT_KEYS[key]] = parse_decimal(
                raw, field=_MONEY_RESULT_KEYS[key], row=row
            )
        elif key in _RATIO_RESULT_KEYS:
            values[_RATIO_RESULT_KEYS[key]] = parse_decimal(
                raw, field=_RATIO_RESULT_KEYS[key], row=row
            )
        elif key in _COUNT_RESULT_KEYS:
            match = _COUNT_WITH_PERCENT.match(raw)
            if match is None:
                raise IngestError(
                    "invalid_decimal",
                    f"Results value {raw!r} for {key!r} is not a count.",
                    details={"raw": raw},
                )
            number = parse_decimal(match.group(1), field=key, row=row)
            values[_COUNT_RESULT_KEYS[key]] = int(number)

    return ParsedResults(raw=dict(report.results), **values)


def parse_balance(report: ParsedReport) -> ParsedBalance | None:
    if not report.balance:
        return None

    values: dict[str, Decimal | None] = {}
    row = report.positions.title_row
    for key, raw in report.balance.items():
        if key == "margin_level" and raw.endswith("%"):
            raw = raw[:-1].strip()
        values[key] = parse_optional_decimal(raw, field=key, row=row)
    return ParsedBalance(**values)
