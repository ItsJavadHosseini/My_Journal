"""Date helpers shared by routes and services.

Rules:

* naive datetimes supplied by clients are interpreted as UTC;
* ``start`` bounds are inclusive;
* a date-only ``end`` bound includes that whole day;
* a datetime ``end`` bound is exclusive;
* every returned bound is timezone aware and in UTC.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from trading_journal.core.errors import ValidationError

UTC = timezone.utc


def ensure_utc(value: datetime) -> datetime:
    """Return an aware UTC datetime for a client-supplied value."""
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def parse_bound(value: str | None, *, side: str) -> datetime | None:
    """Parse a ``YYYY-MM-DD`` or ISO-8601 datetime bound.

    Args:
        value: The raw query parameter.
        side: ``"start"`` (inclusive) or ``"end"`` (exclusive). A date-only
            end bound is expanded to the following midnight so the whole
            day is included.

    Raises:
        ValidationError: If the value cannot be parsed.
    """
    if value is None or not str(value).strip():
        return None

    text = str(value).strip()

    try:
        if len(text) == 10 and text[4] == "-" and text[7] == "-":
            day = date.fromisoformat(text)
            if side == "end":
                return datetime.combine(day + timedelta(days=1), time.min, UTC)
            return datetime.combine(day, time.min, UTC)

        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError(
            f"Invalid {side} date {value!r}; expected YYYY-MM-DD or an "
            "ISO-8601 datetime.",
            details={"parameter": side, "value": str(value)},
        ) from exc

    return ensure_utc(parsed)


def parse_start_end(
    start: str | None, end: str | None
) -> tuple[datetime | None, datetime | None]:
    """Parse a start/end pair, rejecting an inverted range."""
    start_dt = parse_bound(start, side="start")
    end_dt = parse_bound(end, side="end")

    if start_dt is not None and end_dt is not None and start_dt >= end_dt:
        raise ValidationError(
            "start must be earlier than end.",
            details={"start": start, "end": end},
        )

    return start_dt, end_dt
