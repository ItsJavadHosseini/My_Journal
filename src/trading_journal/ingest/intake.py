"""File intake and format detection (design sections 2 and 8.2).

Input is bytes, never a path chosen by a parser. The extension and the
content signature must agree; the extension alone is never trusted.
CSV is recognised and explicitly refused because P5 is blocked on a real
CSV sample (Q6).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from trading_journal.ingest.errors import IngestError

MAX_IMPORT_BYTES = 25 * 1024 * 1024

SUPPORTED_FORMATS = ("mt5_html", "mt5_xlsx")

_EXTENSION_FORMATS = {
    ".html": "mt5_html",
    ".htm": "mt5_html",
    ".xlsx": "mt5_xlsx",
    ".csv": "csv",
}


@dataclass(frozen=True, slots=True)
class CapturedFile:
    name: str
    sha256: str
    size: int
    format: str
    encoding: str | None
    data: bytes


def decode_html(data: bytes) -> tuple[str, str]:
    """Decode an HTML report, returning text and the encoding used."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return data.decode("utf-16"), "utf-16"
        except UnicodeDecodeError as exc:
            raise IngestError(
                "unsupported_encoding",
                "The HTML file declares a UTF-16 byte-order mark but cannot "
                "be decoded as UTF-16.",
                details={"tried": ["utf-16"]},
            ) from exc

    if data[:3] == b"\xef\xbb\xbf":
        try:
            return data.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError as exc:
            raise IngestError(
                "unsupported_encoding",
                "The HTML file declares UTF-8 but contains invalid bytes.",
                details={"tried": ["utf-8-sig"]},
            ) from exc

    tried = ["utf-8", "cp1252"]
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252"), "cp1252"
    except UnicodeDecodeError as exc:
        raise IngestError(
            "unsupported_encoding",
            "Could not decode the HTML report. Supported encodings: "
            "UTF-8, UTF-16 and Windows-1252.",
            details={"tried": tried},
        ) from exc


def sniff_content(data: bytes) -> str | None:
    """Return ``xlsx``, ``html`` or ``None`` from the bytes alone."""
    if data[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
        return "xlsx"

    probe = data[:8192]
    if probe[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            text = probe.decode("utf-16", errors="ignore").lower()
        except UnicodeDecodeError:
            text = ""
    else:
        text = probe.decode("utf-8", errors="ignore").lower()
        if "<" not in text:
            text = probe.decode("cp1252", errors="ignore").lower()

    if "<table" in text or "<html" in text or "<tr" in text:
        return "html"
    return None


def capture(
    data: bytes,
    file_name: str,
    *,
    max_bytes: int = MAX_IMPORT_BYTES,
) -> CapturedFile:
    """Validate size/format and hash the exact uploaded bytes."""
    if not data:
        raise IngestError(
            "validation_error",
            "The uploaded file is empty.",
            details={"reason": "empty_file"},
        )

    if len(data) > max_bytes:
        raise IngestError(
            "payload_too_large",
            f"The file exceeds the {max_bytes} byte import limit.",
            details={"size": len(data), "limit": max_bytes},
        )

    name = Path(file_name).name or "upload"
    extension = Path(name).suffix.lower()
    declared = _EXTENSION_FORMATS.get(extension)
    detected_kind = sniff_content(data)
    detected = {
        "xlsx": "mt5_xlsx",
        "html": "mt5_html",
    }.get(detected_kind or "")

    if declared == "csv" or (declared is None and extension == ".csv"):
        raise IngestError(
            "unsupported_media_type",
            "CSV import is not implemented in P1: P5 is blocked on a real "
            "CSV sample (Q6).",
            details={
                "detected": "csv",
                "supported": list(SUPPORTED_FORMATS),
            },
        )

    if declared is None and detected is None:
        raise IngestError(
            "unsupported_media_type",
            f"Unsupported file type {extension or '(none)'!r}. Supported "
            "formats: MT5 HTML and MT5 XLSX.",
            details={"detected": "unknown", "supported": list(SUPPORTED_FORMATS)},
        )

    if declared is not None and detected is not None and declared != detected:
        raise IngestError(
            "unsupported_media_type",
            f"The file extension {extension!r} does not match its content "
            f"({detected}).",
            details={"declared": declared, "detected": detected},
        )

    source_format = declared or detected
    assert source_format in SUPPORTED_FORMATS

    encoding: str | None = None
    if source_format == "mt5_html":
        _, encoding = decode_html(data)

    return CapturedFile(
        name=name,
        sha256=hashlib.sha256(data).hexdigest(),
        size=len(data),
        format=source_format,
        encoding=encoding,
        data=data,
    )
