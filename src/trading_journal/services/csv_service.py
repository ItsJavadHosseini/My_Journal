"""CSV import and export for trades.

Documented format (also in the README):

* UTF-8, comma separated, RFC 4180 quoting; a UTF-8 BOM is tolerated.
* Header row with the exact column names below; column order is ignored.
* Timestamps are ISO-8601 (``2026-01-05T10:00:00`` or with an offset).
  Naive timestamps are interpreted as UTC.
* ``.`` is the only decimal separator. A comma is accepted only as a
  strict thousands separator before a dot (``1,234.50``); any other comma
  is rejected with a row error instead of being deleted, which used to
  turn ``1,5`` into ``15``.
* ``status`` accepts ``planned``, ``open``, ``closed`` and ``cancelled``.
  A cancelled row is stored exactly as ``POST /trades/{id}/cancel``
  leaves it, so an export can be re-imported without edits.
* ``tags`` are separated by ``;`` inside one column.
* Required columns: ``symbol``, ``direction``, ``entry_time``,
  ``entry_price``, ``position_size``.
* Row numbers in errors are 1-based data rows (the header is not row 1).

Invalid rows never partially import: the whole request fails with the row
errors unless ``skip_invalid=true`` is set explicitly.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from trading_journal.core.config import get_settings
from trading_journal.core.errors import (
    ConflictError,
    PayloadTooLargeError,
    ValidationError,
)
from trading_journal.models import Trade, TradingPlan
from trading_journal.schemas.risk import CsvDuplicateRow, CsvRowError
from trading_journal.schemas.trade import TradeCreate
from trading_journal.services.trade_service import TradeService
from trading_journal.utils.dates import ensure_utc, parse_start_end

#: Columns written by the export endpoint. This list is the stable
#: contract: new columns may be appended, existing ones are never renamed.
EXPORT_COLUMNS: tuple[str, ...] = (
    "trade_id",
    "account_id",
    "position_id",
    "symbol",
    "market",
    "direction",
    "setup_name",
    "strategy_name",
    "timeframe",
    "session",
    "status",
    "plan_id",
    "position_size",
    "contract_size",
    "entry_time",
    "entry_price",
    "exit_time",
    "exit_price",
    "stop_loss",
    "take_profit",
    "gross_pnl",
    "commission",
    "swap",
    "other_fees",
    "net_pnl",
    "initial_risk_amount",
    "risk_percentage",
    "planned_reward_risk_ratio",
    "realized_r_multiple",
    "execution_notes",
    "tags",
    "created_at",
    "updated_at",
)

REQUIRED_COLUMNS = (
    "symbol",
    "direction",
    "entry_time",
    "entry_price",
    "position_size",
)

#: Alternative header names accepted on import.
COLUMN_ALIASES: dict[str, str] = {
    "volume": "position_size",
    "lots": "position_size",
    "open_time": "entry_time",
    "close_time": "exit_time",
    "ticket": "position_id",
    "type": "direction",
}

DECIMAL_PATTERN = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)$")

#: A comma is acceptable only where it is unambiguously a thousands
#: separator: grouped digits followed by a dot decimal.
GROUPED_DECIMAL_PATTERN = re.compile(r"^[+-]?\d{1,3}(,\d{3})+\.\d+$")

OPTIONAL_DECIMAL_COLUMNS = (
    "contract_size",
    "stop_loss",
    "take_profit",
    "exit_price",
    "commission",
    "swap",
    "other_fees",
    "gross_pnl",
    "net_pnl",
    "initial_risk_amount",
    "risk_percentage",
    "planned_reward_risk_ratio",
    "realized_r_multiple",
)

OPTIONAL_TEXT_COLUMNS = (
    "position_id",
    "market",
    "setup_name",
    "strategy_name",
    "timeframe",
    "session",
    "execution_notes",
    "plan_id",
    "trade_id",
    "status",
)


@dataclass
class _Row:
    """One parsed CSV row: its payload or the reasons it is unusable."""

    number: int
    payload: TradeCreate | None = None
    errors: list[CsvRowError] = field(default_factory=list)
    #: The row asks for a cancelled trade. ``TradeCreate`` deliberately does
    #: not accept that status, so the row is created as planned and then
    #: cancelled through the same service transition the API uses.
    cancelled: bool = False

    @property
    def key(self) -> tuple[str, str, str, str] | None:
        """Deduplication key derived from the validated payload."""
        if self.payload is None:
            return None
        payload = self.payload
        return (
            str(payload.account_id),
            payload.position_id or "",
            payload.symbol.upper(),
            ensure_utc(payload.entry_time).isoformat(),
        )


@dataclass
class _Prepared:
    rows_read: int
    rows: list[_Row]
    errors: list[CsvRowError]
    duplicates: list[CsvDuplicateRow]


class CsvService:
    """Import and export trades as CSV."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.trades = TradeService(session)

    # --- decoding -------------------------------------------------------

    @staticmethod
    def decode(data: bytes, filename: str) -> str:
        """Check size and decode an uploaded file as UTF-8 text."""
        limit = get_settings().max_csv_upload_bytes
        if len(data) > limit:
            raise PayloadTooLargeError(
                f"File is {len(data)} bytes; the limit is {limit} bytes.",
                details={"limit": limit, "size": len(data)},
            )
        if not data:
            raise ValidationError("The uploaded file is empty.")

        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValidationError(
                "The uploaded file is not valid UTF-8 text."
            ) from exc

    # --- parsing --------------------------------------------------------

    def prepare(
        self,
        data: bytes,
        filename: str,
        account_id: UUID | None,
    ) -> _Prepared:
        """Validate a file without writing anything."""
        text = self.decode(data, filename)

        try:
            reader = csv.reader(io.StringIO(text))
            records = list(reader)
        except csv.Error as exc:
            raise ValidationError(
                f"The file could not be parsed as CSV: {exc}"
            ) from exc

        records = [record for record in records if _is_meaningful(record)]
        if not records:
            raise ValidationError("The file contains no header row.")

        header = [_normalize_header(cell) for cell in records[0]]
        header = [COLUMN_ALIASES.get(name, name) for name in header]

        missing = [name for name in REQUIRED_COLUMNS if name not in header]
        if missing:
            raise ValidationError(
                "The file is missing required columns: "
                + ", ".join(missing),
                details={"missing_columns": missing, "columns": header},
            )

        rows: list[_Row] = []
        errors: list[CsvRowError] = []

        for index, record in enumerate(records[1:], start=1):
            raw = {
                name: (record[position].strip() if position < len(record) else "")
                for position, name in enumerate(header)
                if name
            }
            row = self._build_row(raw, index, account_id)
            rows.append(row)
            errors.extend(row.errors)

        duplicates = self._find_duplicates(rows)

        return _Prepared(
            rows_read=len(rows),
            rows=rows,
            errors=errors,
            duplicates=duplicates,
        )

    def _build_row(
        self,
        raw: dict[str, str],
        number: int,
        default_account_id: UUID | None,
    ) -> _Row:
        row = _Row(number=number)
        errors = row.errors

        def reject(column: str, message: str) -> None:
            errors.append(
                CsvRowError(row=number, column=column, message=message)
            )

        # --- account ---------------------------------------------------
        account_id = default_account_id
        if account_id is None:
            raw_account = raw.get("account_id", "")
            if raw_account:
                try:
                    account_id = UUID(raw_account)
                except ValueError:
                    reject(
                        "account_id",
                        f"{raw_account!r} is not a valid UUID.",
                    )
            else:
                reject(
                    "account_id",
                    "Missing account: pass ?account_id=... or add an "
                    "account_id column.",
                )

        # --- required text ---------------------------------------------
        symbol = raw.get("symbol", "")
        if not symbol:
            reject("symbol", "symbol is required.")

        direction = raw.get("direction", "").upper()
        if direction not in ("BUY", "SELL"):
            reject(
                "direction",
                "direction must be BUY or SELL "
                f"(got {raw.get('direction', '')!r}).",
            )

        # --- timestamps -------------------------------------------------
        entry_time = _parse_datetime(raw.get("entry_time", ""))
        if entry_time is None:
            reject(
                "entry_time",
                "entry_time is required and must be ISO-8601 "
                "(YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS).",
            )

        exit_time = None
        raw_exit = raw.get("exit_time", "")
        if raw_exit:
            exit_time = _parse_datetime(raw_exit)
            if exit_time is None:
                reject("exit_time", f"{raw_exit!r} is not a valid timestamp.")

        if entry_time is not None and exit_time is not None:
            if exit_time < entry_time:
                reject("exit_time", "exit_time is earlier than entry_time.")

        # --- decimals ---------------------------------------------------
        entry_price = _parse_decimal(raw.get("entry_price", ""))
        if entry_price is None:
            reject(
                "entry_price",
                _decimal_error("entry_price", raw.get("entry_price", "")),
            )
        elif entry_price <= 0:
            reject("entry_price", "entry_price must be greater than zero.")

        position_size = _parse_decimal(raw.get("position_size", ""))
        if position_size is None:
            reject(
                "position_size",
                _decimal_error("position_size", raw.get("position_size", "")),
            )
        elif position_size <= 0:
            reject("position_size", "position_size must be greater than zero.")

        optionals: dict[str, Any] = {}
        for column in OPTIONAL_DECIMAL_COLUMNS:
            raw_value = raw.get(column, "")
            if not raw_value:
                optionals[column] = None
                continue
            value = _parse_decimal(raw_value)
            if value is None:
                reject(column, _decimal_error(column, raw_value))
            else:
                optionals[column] = value

        # --- status -----------------------------------------------------
        status = raw.get("status", "").lower()
        if not status:
            status = "closed" if exit_time is not None else "open"
        if status not in ("planned", "open", "closed", "cancelled"):
            reject(
                "status",
                "status must be planned, open, closed, or cancelled "
                f"(got {raw.get('status', '')!r}).",
            )
        if status == "cancelled" and exit_time is not None:
            reject("status", "a cancelled trade cannot have exit data.")

        row.cancelled = status == "cancelled"
        if row.cancelled and any(
            optionals[column] is not None
            for column in ("gross_pnl", "net_pnl", "realized_r_multiple")
        ):
            reject("status", "a cancelled trade cannot carry P&L values.")

        # --- plan / trade ids -------------------------------------------
        plan_id = _parse_uuid(raw.get("plan_id", ""), "plan_id", reject)
        if plan_id is not None and self.session.get(
            TradingPlan, str(plan_id)
        ) is None:
            reject("plan_id", f"Trading plan {plan_id} does not exist.")

        trade_id = _parse_uuid(raw.get("trade_id", ""), "trade_id", reject)

        # --- tags --------------------------------------------------------
        tags = [
            tag.strip()
            for tag in raw.get("tags", "").split(";")
            if tag.strip()
        ]

        if errors:
            return row

        assert account_id is not None
        assert entry_time is not None
        assert entry_price is not None
        assert position_size is not None

        try:
            row.payload = TradeCreate(
                account_id=account_id,
                trade_id=trade_id,
                symbol=symbol,
                direction=direction,  # type: ignore[arg-type]
                position_size=position_size,
                entry_time=entry_time,
                entry_price=entry_price,
                # A cancelled row is replayed through /cancel below.
                status="planned" if row.cancelled else status,  # type: ignore[arg-type]
                position_id=raw.get("position_id") or None,
                market=raw.get("market") or None,
                setup_name=raw.get("setup_name") or None,
                strategy_name=raw.get("strategy_name") or None,
                timeframe=raw.get("timeframe") or None,
                session=raw.get("session") or None,
                plan_id=plan_id,
                stop_loss=optionals["stop_loss"],
                take_profit=optionals["take_profit"],
                exit_time=exit_time,
                exit_price=optionals["exit_price"],
                contract_size=optionals["contract_size"],
                commission=optionals["commission"],
                swap=optionals["swap"],
                other_fees=optionals["other_fees"],
                gross_pnl=optionals["gross_pnl"],
                net_pnl=optionals["net_pnl"],
                initial_risk_amount=optionals["initial_risk_amount"],
                risk_percentage=optionals["risk_percentage"],
                planned_reward_risk_ratio=optionals[
                    "planned_reward_risk_ratio"
                ],
                realized_r_multiple=optionals["realized_r_multiple"],
                execution_notes=raw.get("execution_notes") or None,
                tags=tags,
            )
        except Exception as exc:  # pydantic ValidationError or similar
            row.payload = None
            _record_payload_errors(exc, number, errors)

        return row

    def _find_duplicates(self, rows: list[_Row]) -> list[CsvDuplicateRow]:
        """Compare rows with stored trades and with each other."""
        valid = [row for row in rows if row.payload is not None]
        if not valid:
            return []

        account_ids = {str(row.payload.account_id) for row in valid}  # type: ignore[union-attr]
        wanted_ids = {
            str(row.payload.trade_id)
            for row in valid
            if row.payload.trade_id is not None  # type: ignore[union-attr]
        }

        existing_ids: set[str] = set()
        existing_keys: set[tuple[str, str, str, str]] = set()

        if account_ids:
            stored = self.session.scalars(
                select(Trade).where(Trade.account_id.in_(account_ids))
            )
            for trade in stored:
                existing_ids.add(str(trade.trade_id))
                existing_keys.add(
                    (
                        str(trade.account_id),
                        trade.position_id or "",
                        (trade.symbol or "").upper(),
                        ensure_utc(trade.entry_time).isoformat(),  # type: ignore[arg-type]
                    )
                )

        duplicates: list[CsvDuplicateRow] = []
        seen_ids: set[str] = set()
        seen_keys: set[tuple[str, str, str, str]] = set()

        for row in valid:
            payload = row.payload
            assert payload is not None

            if payload.trade_id is not None and str(
                payload.trade_id
            ) in existing_ids:
                duplicates.append(
                    CsvDuplicateRow(
                        row=row.number,
                        reason="trade_id already exists in the journal",
                        existing_trade_id=payload.trade_id,
                    )
                )
                continue

            key = row.key
            if key is None:
                continue

            if key in seen_keys or (
                payload.trade_id is not None
                and str(payload.trade_id) in seen_ids
            ):
                duplicates.append(
                    CsvDuplicateRow(
                        row=row.number,
                        reason="duplicated inside this file",
                        existing_trade_id=None,
                    )
                )
                continue

            if key in existing_keys:
                duplicates.append(
                    CsvDuplicateRow(
                        row=row.number,
                        reason=(
                            "an identical trade already exists "
                            "(same account, position id, symbol and "
                            "entry time)"
                        ),
                        existing_trade_id=None,
                    )
                )
                continue

            seen_keys.add(key)
            if payload.trade_id is not None:
                seen_ids.add(str(payload.trade_id))

        return duplicates

    # --- public operations ---------------------------------------------

    def preview(
        self,
        data: bytes,
        filename: str,
        account_id: UUID | None,
    ) -> Any:
        """Validate a file and describe what would be imported."""
        prepared = self.prepare(data, filename, account_id)
        valid_rows = [
            row for row in prepared.rows if row.payload is not None
        ]

        from trading_journal.schemas.risk import CsvPreviewResponse

        return CsvPreviewResponse(
            filename=filename,
            rows_read=prepared.rows_read,
            valid_rows=len(valid_rows),
            invalid_rows=len(prepared.rows) - len(valid_rows),
            duplicate_rows=len(prepared.duplicates),
            errors=prepared.errors,
            duplicates=prepared.duplicates,
            trades=[
                _preview_payload(row.payload, cancelled=row.cancelled)
                for row in valid_rows
            ],
            committed=False,
        )

    def import_file(
        self,
        data: bytes,
        filename: str,
        account_id: UUID | None,
        *,
        dedupe_strategy: str = "skip",
        skip_invalid: bool = False,
    ) -> Any:
        """Validate and store a CSV file in one transaction."""
        prepared = self.prepare(data, filename, account_id)

        invalid = [
            row for row in prepared.rows if row.payload is None
        ]
        if invalid and not skip_invalid:
            raise ValidationError(
                f"{len(invalid)} of {prepared.rows_read} rows are invalid; "
                "nothing was imported. Fix the rows or resend with "
                "skip_invalid=true.",
                details={
                    "errors": [
                        error.model_dump(mode="json")
                        for error in prepared.errors
                    ]
                },
            )

        if prepared.duplicates and dedupe_strategy == "error":
            raise ConflictError(
                f"{len(prepared.duplicates)} duplicate rows were found and "
                "dedupe_strategy is 'error'.",
                details={
                    "duplicates": [
                        {"row": item.row, "reason": item.reason}
                        for item in prepared.duplicates
                    ]
                },
            )

        duplicate_rows = {item.row for item in prepared.duplicates}

        from trading_journal.schemas.risk import CsvImportResponse

        imported = skipped = replaced = 0

        for row in prepared.rows:
            if row.payload is None:
                continue

            payload = row.payload

            if payload.trade_id is not None:
                existing = self.session.get(Trade, str(payload.trade_id))
                if existing is not None:
                    if str(existing.account_id) == str(payload.account_id):
                        # Same journal: the dedupe strategy decides above.
                        pass
                    else:
                        # Copying an export into another account: the file
                        # carries identifiers from the source journal, so
                        # the copy gets a fresh identity.
                        payload = payload.model_copy(update={"trade_id": None})

            if row.number in duplicate_rows:
                if dedupe_strategy == "replace":
                    self._replace_existing(row)
                    replaced += 1
                else:
                    skipped += 1
                    continue

            created = self.trades.create(payload)
            if row.cancelled:
                # Identical to POST /trades/{trade_id}/cancel, so the stored
                # row matches what the API would have produced.
                self.trades.cancel(UUID(str(created.trade_id)))
            imported += 1

        valid_rows = [
            row for row in prepared.rows if row.payload is not None
        ]

        return CsvImportResponse(
            filename=filename,
            rows_read=prepared.rows_read,
            valid_rows=len(valid_rows),
            invalid_rows=len(prepared.rows) - len(valid_rows),
            duplicate_rows=len(prepared.duplicates),
            errors=prepared.errors,
            duplicates=prepared.duplicates,
            trades=[
                _preview_payload(row.payload, cancelled=row.cancelled)
                for row in valid_rows
            ],
            committed=True,
            imported=imported,
            skipped=skipped,
            replaced=replaced,
        )

    def _replace_existing(self, row: _Row) -> None:
        """Delete the stored trade that a row duplicates, then re-add it."""
        payload = row.payload
        assert payload is not None

        if payload.trade_id is not None:
            existing = self.session.get(Trade, str(payload.trade_id))
            if existing is not None:
                self.session.delete(existing)
                self.session.flush()
                return

        key = row.key
        assert key is not None

        stored = self.session.scalars(
            select(Trade).where(Trade.account_id == key[0])
        )
        for trade in stored:
            trade_key = (
                str(trade.account_id),
                trade.position_id or "",
                (trade.symbol or "").upper(),
                ensure_utc(trade.entry_time).isoformat(),  # type: ignore[arg-type]
            )
            if trade_key == key:
                self.session.delete(trade)
                self.session.flush()
                return

        raise ConflictError(
            "The trade marked for replacement could not be found anymore."
        )

    def export(
        self,
        *,
        account_id: UUID | None = None,
        start: str | None = None,
        end: str | None = None,
    ) -> str:
        """Serialize trades as CSV text (UTF-8, RFC 4180)."""
        start_dt, end_dt = parse_start_end(start, end)

        stmt = select(Trade)
        if account_id is not None:
            stmt = stmt.where(Trade.account_id == str(account_id))
        if start_dt is not None:
            stmt = stmt.where(Trade.entry_time >= start_dt)
        if end_dt is not None:
            stmt = stmt.where(Trade.entry_time < end_dt)
        stmt = stmt.order_by(Trade.entry_time, Trade.trade_id)

        buffer = io.StringIO()
        writer = csv.DictWriter(
            buffer, fieldnames=list(EXPORT_COLUMNS), extrasaction="ignore"
        )
        writer.writeheader()

        for trade in self.session.scalars(stmt):
            writer.writerow(_export_row(trade))

        return buffer.getvalue()


# --- module helpers ------------------------------------------------------


def _is_meaningful(record: list[str]) -> bool:
    return any(cell.strip() for cell in record)


def _normalize_header(value: str) -> str:
    return value.strip().lstrip("\ufeff").lower().replace(" ", "_")


def _parse_datetime(value: str) -> datetime | None:
    """Parse an ISO-8601 timestamp; naive values are treated as UTC."""
    text = value.strip()
    if not text:
        return None

    normalized = text.replace("Z", "+00:00")
    try:
        if len(normalized) == 10:
            parsed = datetime.fromisoformat(normalized)
        else:
            parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _decimal_error(label: str, raw_value: str) -> str:
    """Explain why a decimal cell was rejected.

    A comma is the interesting case: it used to be deleted, so ``1,5`` was
    silently read as ``15``. Name the rule instead of a generic message.
    """
    text = raw_value.strip()
    if "," in text:
        return (
            f"{label} {text!r} must use '.' as the decimal separator; "
            "commas are only accepted as strict thousands separators "
            "before a dot (for example 1,234.50)."
        )
    if not text:
        return f"{label} is required and must be a decimal number."
    return f"{label} {text!r} is not a valid decimal number."


def _parse_decimal(value: str) -> Decimal | None:
    """Parse a plain decimal; returns ``None`` when the text is invalid.

    ``.`` is the only decimal separator. Commas are removed only when they
    are unambiguously thousands separators (``1,234.50``); removing every
    comma turned ``1,5`` into ``15``.
    """
    text = value.strip()
    if not text:
        return None
    if "," in text:
        if not GROUPED_DECIMAL_PATTERN.fullmatch(text):
            return None
        text = text.replace(",", "")
    if not DECIMAL_PATTERN.match(text):
        return None
    try:
        result = Decimal(text)
    except InvalidOperation:
        return None
    if not result.is_finite():
        return None
    return result


def _parse_uuid(
    value: str,
    column: str,
    reject: Any,
) -> UUID | None:
    text = value.strip()
    if not text:
        return None
    try:
        return UUID(text)
    except ValueError:
        reject(column, f"{text!r} is not a valid UUID.")
        return None


def _record_payload_errors(
    exc: Exception,
    number: int,
    errors: list[CsvRowError],
) -> None:
    """Turn a Pydantic validation error into row errors."""
    reported = False
    if hasattr(exc, "errors"):
        for error in exc.errors():  # type: ignore[union-attr]
            location = ".".join(
                str(part) for part in error.get("loc", ()) if part != "body"
            )
            errors.append(
                CsvRowError(
                    row=number,
                    column=location or None,
                    message=error.get("msg", "Invalid value"),
                )
            )
            reported = True
    if not reported:
        errors.append(
            CsvRowError(row=number, column=None, message=str(exc) or "Invalid row")
        )


def _format_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return ensure_utc(value).isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _preview_payload(
    payload: TradeCreate | None, *, cancelled: bool = False
) -> dict[str, Any]:
    """A JSON-safe projection of an accepted row."""
    if payload is None:
        return {}
    data = payload.model_dump(mode="json")
    data["tags"] = list(payload.tags)
    if cancelled:
        # The payload is built as planned; the preview shows the outcome.
        data["status"] = "cancelled"
    return data


def _export_row(trade: Trade) -> dict[str, str]:
    """Map a stored trade onto the export columns."""
    tags = ";".join(tag.name for tag in trade.tags)
    return {
        "trade_id": str(trade.trade_id),
        "account_id": str(trade.account_id),
        "position_id": _format_value(trade.position_id),
        "symbol": trade.symbol,
        "market": _format_value(trade.market),
        "direction": trade.direction,
        "setup_name": _format_value(trade.setup_name),
        "strategy_name": _format_value(trade.strategy_name),
        "timeframe": _format_value(trade.timeframe),
        "session": _format_value(trade.session),
        "status": trade.status,
        "plan_id": _format_value(trade.plan_id),
        "position_size": _format_value(trade.volume),
        "contract_size": _format_value(trade.contract_size),
        "entry_time": _format_value(trade.entry_time),
        "entry_price": _format_value(trade.entry_price),
        "exit_time": _format_value(trade.exit_time),
        "exit_price": _format_value(trade.exit_price),
        "stop_loss": _format_value(trade.stop_loss),
        "take_profit": _format_value(trade.take_profit),
        "gross_pnl": _format_value(trade.gross_pnl),
        "commission": _format_value(trade.commission),
        "swap": _format_value(trade.swap),
        "other_fees": _format_value(trade.other_fees),
        "net_pnl": _format_value(trade.net_pnl),
        "initial_risk_amount": _format_value(trade.initial_risk_amount),
        "risk_percentage": _format_value(trade.risk_percentage),
        "planned_reward_risk_ratio": _format_value(
            trade.planned_reward_risk_ratio
        ),
        "realized_r_multiple": _format_value(trade.realized_r_multiple),
        "execution_notes": _format_value(trade.execution_notes),
        "tags": tags,
        "created_at": _format_value(trade.created_at),  # type: ignore[arg-type]
        "updated_at": _format_value(trade.updated_at),  # type: ignore[arg-type]
    }
