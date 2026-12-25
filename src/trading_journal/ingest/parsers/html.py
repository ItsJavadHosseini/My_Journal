"""HTML report parser: returns a raw visible-cell grid, nothing more."""

from __future__ import annotations

import re
from bs4 import BeautifulSoup
from bs4.element import Tag

from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.intake import decode_html
from trading_journal.ingest.models import GridRow, RawGrid

_HIDDEN_STYLE_TOKENS = ("display:none", "visibility:hidden")


def _visible_cells(tr: Tag) -> tuple[tuple[str, ...], int]:
    """Extract visible cells; hidden placeholders never shift a column.

    The sample contains 110 hidden cells; dropping them without also
    dropping the column is what keeps the grid aligned with the header.
    """
    values: list[str] = []
    hidden = 0

    for cell in tr.find_all(["th", "td"], recursive=False):
        classes = cell.get("class", [])
        if isinstance(classes, str):
            classes = classes.split()
        if any(str(name).lower() == "hidden" for name in classes):
            hidden += 1
            continue

        style = re.sub(r"\s+", "", str(cell.get("style", "")).lower())
        if any(token in style for token in _HIDDEN_STYLE_TOKENS):
            hidden += 1
            continue

        values.append(cell.get_text(" ", strip=True))

    return tuple(values), hidden


def _is_positions_title(row: GridRow) -> bool:
    non_empty = [cell for cell in row.cells if cell.strip()]
    return (
        len(non_empty) == 1
        and non_empty[0].strip().lower() == "positions"
    )


def _select_table(soup: BeautifulSoup) -> Tag:
    tables = soup.find_all("table")
    if not tables:
        raise IngestError(
            "malformed_file",
            "The HTML report contains no table.",
        )

    matching: list[Tag] = []
    for table in tables:
        for index, tr in enumerate(table.find_all("tr")):
            cells, _ = _visible_cells(tr)
            if _is_positions_title(GridRow(number=index + 1, cells=cells)):
                matching.append(table)
                break

    if len(matching) == 1:
        return matching[0]
    if len(matching) > 1:
        raise IngestError(
            "ambiguous_section",
            "Multiple HTML tables contain a 'Positions' section title; "
            "refusing to guess.",
            details={"tables": len(matching)},
        )
    if len(tables) == 1:
        return tables[0]

    raise IngestError(
        "missing_section",
        "No HTML table contains a 'Positions' section.",
    )


def parse_html(data: bytes) -> RawGrid:
    text, _encoding = decode_html(data)
    soup = BeautifulSoup(text, "html.parser")
    table = _select_table(soup)

    rows: list[GridRow] = []
    hidden_cells = 0
    for index, tr in enumerate(table.find_all("tr"), start=1):
        cells, hidden = _visible_cells(tr)
        hidden_cells += hidden
        rows.append(GridRow(number=index, cells=cells))

    if not rows:
        raise IngestError("malformed_file", "The HTML table has no rows.")

    return RawGrid(rows=tuple(rows), hidden_cells=hidden_cells)
