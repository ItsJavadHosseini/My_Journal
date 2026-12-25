"""Structured errors raised by the pure ingest pipeline.

The codes mirror the approved failure matrix in the design (Revision 19,
section 8.2) so the future HTTP layer can map them without re-classifying
exceptions. Nothing here imports the database or the web framework.
"""

from __future__ import annotations

from typing import Any, Mapping

BLOCKING = "blocking"
WARNING = "warning"
INFO = "info"


class IngestError(ValueError):
    """A file-level rejection with a stable machine-readable code.

    Attributes:
        code: stable error code, e.g. ``ambiguous_decimal``.
        message: safe, human-readable explanation.
        source_row: 1-based row in the delivered file, when applicable.
        details: structured context (never secrets, never stack traces).
    """

    def __init__(
        self,
        code: str,
        message: str,
        *,
        source_row: int | None = None,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.source_row = source_row
        self.details = dict(details or {})
        super().__init__(message)

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
        }
        if self.source_row is not None:
            payload["source_row"] = self.source_row
        if self.details:
            payload["details"] = dict(self.details)
        return payload
