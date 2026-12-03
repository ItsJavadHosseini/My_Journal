"""Custom SQLAlchemy column types.

Two behaviours matter for this project:

``Money``
    Financial values must keep exact decimal precision. SQLite has no
    decimal type, so on SQLite values are stored as canonical decimal
    *text* (the same representation the original desktop application
    used). On databases with a native decimal type (e.g. PostgreSQL) the
    value is stored as ``NUMERIC``. Numeric comparison in SQL is only
    available on the latter; the application performs numeric filtering on
    SQLite in Python, which is documented in the README.

``UTCDateTime``
    Timestamps are stored as ISO-8601 text in UTC. Naive values supplied
    by callers are interpreted as UTC, and every value read back is
    timezone aware.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import DateTime, Numeric, String, TypeDecorator

UTC = timezone.utc


class Money(TypeDecorator):
    """Exact decimal money value stored as text on SQLite."""

    impl = String
    cache_ok = True

    def __init__(self, length: int = 40) -> None:
        super().__init__(length=length)
        self.length = length

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "sqlite":
            return dialect.type_descriptor(String(self.length))
        return dialect.type_descriptor(Numeric(20, 8))

    @staticmethod
    def _to_decimal(value: Any) -> Decimal | None:
        if value is None:
            return None
        if isinstance(value, Decimal):
            decimal_value = value
        else:
            try:
                decimal_value = Decimal(str(value))
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(f"Invalid decimal value: {value!r}") from exc
        if not decimal_value.is_finite():
            raise ValueError(f"Decimal value must be finite: {value!r}")
        return decimal_value

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        decimal_value = self._to_decimal(value)
        if decimal_value is None:
            return None
        if dialect.name == "sqlite":
            # Fixed-point notation, never scientific notation.
            return format(decimal_value, "f")
        return decimal_value

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, Decimal):
            return value
        return Decimal(str(value))


class UTCDateTime(TypeDecorator):
    """Timezone-aware datetime stored as ISO-8601 UTC text on SQLite."""

    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "sqlite":
            return dialect.type_descriptor(String(40))
        return dialect.type_descriptor(DateTime(timezone=True))

    @staticmethod
    def _coerce(value: Any) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, str):
            text = value.strip()
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            if "T" not in text and " " in text:
                text = text.replace(" ", "T", 1)
            try:
                parsed = datetime.fromisoformat(text)
            except ValueError as exc:
                raise ValueError(f"Invalid datetime value: {value!r}") from exc
        else:
            raise TypeError(f"Cannot interpret {value!r} as a datetime.")

        if parsed.tzinfo is None or parsed.utcoffset() is None:
            # Stored or supplied without offset: interpreted as UTC.
            return parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        parsed = self._coerce(value)
        if parsed is None:
            return None
        if dialect.name == "sqlite":
            return parsed.replace(tzinfo=None).isoformat(sep="T")
        return parsed

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        return self._coerce(value)
