"""Shared Pydantic building blocks.

``Money`` keeps exact decimal precision on the way out: JSON responses
carry decimal strings (for example ``"-21.25"``) instead of floats.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, PlainSerializer

def _decimal_to_str(value: Decimal | None) -> str | None:
    if value is None:
        return None
    # Drop insignificant trailing zeros (0.100 -> 0.1) without ever
    # producing scientific notation.
    normalized = value.normalize()
    return format(normalized, "f")


#: Monetary / numeric value serialized as an exact decimal string.
Money = Annotated[
    Decimal | None,
    PlainSerializer(_decimal_to_str, return_type=str | None, when_used="json"),
]

T = TypeVar("T")


class APIModel(BaseModel):
    """Base model for every request and response schema."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        extra="forbid",
    )


class Page(APIModel, Generic[T]):
    """Uniform pagination envelope for list endpoints."""

    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


def build_page(items: list[T], total: int, page: int, page_size: int) -> Page[T]:
    """Create a :class:`Page` with a consistent page count."""
    pages = (total + page_size - 1) // page_size if page_size else 0
    return Page(items=items, total=total, page=page, page_size=page_size, pages=pages)
