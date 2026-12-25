"""Single coercion layer for numbers and timestamps.

Design Revision 19, sections 6.2 and 7.2, plus the failure matrix in
section 8.2. There is exactly one decimal parser and one datetime format
list in ``ingest/``; parsers and the mapper both call these functions.

Decimal rules (deliberately conservative):
    * U+2212 minus, NBSP and Unicode spaces are normalised.
    * Spaces between digits are thousands separators (``4 413.86``).
    * ``1,234.56`` is unambiguous English grouping.
    * A lone comma (``1,5``) is ``ambiguous_decimal`` — never guessed.
    * ``1,234`` with a single group is also ambiguous, because a
      comma-decimal locale would read it as 1.234.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.models import TimeBasis

DATETIME_FORMATS: tuple[str, ...] = (
    "%Y.%m.%d %H:%M:%S",
    "%Y.%m.%d %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%d %H:%M",
    "%Y.%m.%d",
    "%Y-%m-%d",
)

_MINUS_SIGNS = ("\u2212", "\u2013", "\u2014", "\u2015")
_UNICODE_SPACES = ("\u00a0", "\u202f", "\u2009", "\u2007", "\u200b")

_THOUSANDS = re.compile(r"-?\d{1,3}(,\d{3}){2,}")


def normalize_text(value: Any) -> str:
    """Normalise a raw cell to trimmed text with canonical minus/space."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    text = str(value)
    for sign in _MINUS_SIGNS:
        text = text.replace(sign, "-")
    for space in _UNICODE_SPACES:
        text = text.replace(space, " ")
    return re.sub(r"\s+", " ", text).strip()


def parse_decimal(value: Any, *, field: str, row: int) -> Decimal:
    """Parse an exact Decimal or raise ``invalid/ambiguous_decimal``."""
    if isinstance(value, bool):
        raise IngestError(
            "invalid_decimal",
            f"Row {row}: boolean is not a valid {field}.",
            source_row=row,
            details={"field": field, "raw": str(value)},
        )

    if isinstance(value, Decimal):
        number = value
    elif isinstance(value, int):
        number = Decimal(value)
    elif isinstance(value, float):
        number = Decimal(str(value))
    else:
        number = _parse_decimal_text(value, field=field, row=row)

    if not number.is_finite():
        raise IngestError(
            "invalid_decimal",
            f"Row {row}: {field} must be a finite number.",
            source_row=row,
            details={"field": field, "raw": normalize_text(value)},
        )
    return number


def _parse_decimal_text(value: Any, *, field: str, row: int) -> Decimal:
    text = normalize_text(value)
    if not text:
        raise IngestError(
            "invalid_decimal",
            f"Row {row}: {field} is empty.",
            source_row=row,
            details={"field": field},
        )

    # A grouping space is never a decimal separator in MT5 reports.
    text = text.replace(" ", "")

    if "," in text and "." in text:
        if text.rfind(",") < text.rfind("."):
            text = text.replace(",", "")
        else:
            raise IngestError(
                "ambiguous_decimal",
                f"Row {row}: {field} value {text!r} has an ambiguous decimal "
                "separator; refusing to guess.",
                source_row=row,
                details={"field": field, "raw": text},
            )
    elif "," in text:
        if not _THOUSANDS.fullmatch(text):
            raise IngestError(
                "ambiguous_decimal",
                f"Row {row}: {field} value {text!r} has a single comma; "
                "it could be grouping or a decimal comma. Refusing to guess.",
                source_row=row,
                details={"field": field, "raw": text},
            )
        text = text.replace(",", "")

    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise IngestError(
            "invalid_decimal",
            f"Row {row}: invalid {field} value {value!r}.",
            source_row=row,
            details={"field": field, "raw": normalize_text(value)},
        ) from exc


def parse_optional_decimal(
    value: Any,
    *,
    field: str,
    row: int,
) -> Decimal | None:
    """Parse a decimal, mapping a genuinely blank cell to ``None``."""
    if normalize_text(value) == "":
        return None
    return parse_decimal(value, field=field, row=row)


def parse_timestamp(
    value: Any,
    *,
    field: str,
    row: int,
) -> tuple[datetime, TimeBasis]:
    """Parse a timestamp, preserving the broker wall clock (Q1/T1).

    A naive value keeps its wall clock and is explicitly _unconfirmed_.
    An offset-aware value is converted to UTC and labelled ``utc_explicit``;
    it is never re-interpreted as broker local time.
    """
    if isinstance(value, datetime):
        moment = value
    else:
        text = normalize_text(value)
        if not text:
            raise IngestError(
                "invalid_timestamp",
                f"Row {row}: {field} is empty.",
                source_row=row,
                details={"field": field},
            )
        moment = None
        for fmt in DATETIME_FORMATS:
            try:
                moment = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        if moment is None:
            try:
                moment = datetime.fromisoformat(text)
            except ValueError as exc:
                raise IngestError(
                    "invalid_timestamp",
                    f"Row {row}: invalid {field} value {text!r}.",
                    source_row=row,
                    details={"field": field, "raw": text},
                ) from exc

    if moment.tzinfo is not None and moment.utcoffset() is not None:
        return (
            moment.astimezone(timezone.utc).replace(tzinfo=None),
            TimeBasis.UTC_EXPLICIT,
        )
    return moment, TimeBasis.BROKER_LOCAL_UNCONFIRMED


def decimal_text(value: Decimal | None) -> str | None:
    """Stable text form used in issue details and test assertions."""
    if value is None:
        return None
    return format(value, "f")
