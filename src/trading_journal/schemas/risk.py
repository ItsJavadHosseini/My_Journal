"""Schemas for pre-trade risk validation and CSV import/export."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from trading_journal.schemas.common import APIModel, Money


class RiskCheckRequest(APIModel):
    """Validate a proposed trade against an account and (optional) plan."""

    account_id: UUID
    symbol: str = Field(min_length=1, max_length=32)
    direction: Literal["BUY", "SELL"]
    position_size: Decimal = Field(gt=0)
    entry_price: Decimal = Field(gt=0)
    stop_loss: Decimal | None = Field(default=None, gt=0)
    take_profit: Decimal | None = Field(default=None, gt=0)
    plan_id: UUID | None = None
    entry_time: datetime | None = None

    # Instrument metadata. Without it, monetary risk cannot be computed.
    contract_size: Decimal | None = Field(default=None, gt=0)
    quote_to_account_currency_rate: Decimal | None = Field(default=None, gt=0)

    #: Set true when the instrument is quoted in the account currency,
    #: which makes the conversion rate 1.
    same_quote_currency: bool = False

    #: Explicit risk amount, used when the caller already knows it.
    risk_amount: Decimal | None = Field(default=None, ge=0)

    @field_validator("direction", mode="before")
    @classmethod
    def _upper_direction(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value


class RiskIssue(APIModel):
    """A single hard violation or advisory warning."""

    code: str
    message: str
    limit: Money = None
    actual: Money = None


class RiskCheckResponse(APIModel):
    """Outcome of a pre-trade risk check.

    ``violations`` are breaches of configured limits; ``warnings`` flag
    missing information. Passing every check does not mean the trade is
    safe — only that it satisfies the rules recorded in this journal.
    """

    account_id: UUID
    passed: bool

    violations: list[RiskIssue]
    warnings: list[RiskIssue]

    risk_amount: Money = None
    risk_percentage: Money = None
    reward_risk_ratio: Money = None

    reference_balance: Money = None
    account_status: str
    open_positions: int
    aggregate_open_risk: Money = None
    daily_realized_loss: Money = None
    daily_loss_limit: Money = None
    current_drawdown: Money = None
    current_drawdown_percentage: Money = None
    maximum_drawdown_limit: Money = None


# --- CSV -----------------------------------------------------------------


class CsvImportOptions(APIModel):
    """Options controlling a CSV import commit."""

    dedupe_strategy: Literal["skip", "replace", "error"] = "skip"
    skip_invalid: bool = False


class CsvRowError(APIModel):
    row: int
    column: str | None = None
    message: str


class CsvDuplicateRow(APIModel):
    row: int
    reason: str
    existing_trade_id: UUID | None = None


class CsvPreviewResponse(APIModel):
    """Validation-only view of an uploaded CSV file."""

    filename: str
    rows_read: int
    valid_rows: int
    invalid_rows: int
    duplicate_rows: int
    errors: list[CsvRowError]
    duplicates: list[CsvDuplicateRow]
    trades: list[dict]
    committed: bool = False


class CsvImportResponse(CsvPreviewResponse):
    imported: int = 0
    skipped: int = 0
    replaced: int = 0


class CsvExportOptions(APIModel):
    account_id: UUID | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
