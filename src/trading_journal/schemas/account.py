"""Schemas for trading accounts, balance snapshots, and account stats."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from trading_journal.schemas.common import APIModel, Money

AccountType = Literal["personal", "demo", "prop"]
AccountStatus = Literal["active", "paused", "passed", "breached", "closed"]


class AccountCreate(APIModel):
    """Create a trading account."""

    name: str = Field(min_length=1, max_length=120)
    broker_or_prop_firm: str | None = Field(default=None, max_length=120)
    platform: str | None = Field(default=None, max_length=120)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    account_type: AccountType = "personal"
    status: AccountStatus = "active"
    evaluation_stage: str | None = Field(default=None, max_length=40)

    initial_balance: Money = Field(default=None, ge=0)
    initial_equity: Money = Field(default=None, ge=0)

    #: Percent of the reference balance allowed to be lost per day.
    daily_drawdown_limit: Money = Field(default=None, ge=0)
    #: Percent of the reference balance allowed to be lost in total.
    maximum_drawdown_limit: Money = Field(default=None, ge=0)
    #: Absolute profit target in the account currency.
    profit_target: Money = Field(default=None, ge=0)

    start_date: date | None = None
    notes: str | None = None

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if not value.isalpha():
            raise ValueError("currency must be a 3-letter code")
        return value

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be empty")
        return value


class AccountUpdate(APIModel):
    """Partial update of account configuration.

    Fields that are absent keep their current value; fields explicitly set
    to ``null`` are cleared. Configuration changes never rewrite historical
    balances or snapshots.
    """

    name: str | None = Field(default=None, min_length=1, max_length=120)
    broker_or_prop_firm: str | None = Field(default=None, max_length=120)
    platform: str | None = Field(default=None, max_length=120)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    account_type: AccountType | None = None
    status: AccountStatus | None = None
    evaluation_stage: str | None = Field(default=None, max_length=40)
    initial_balance: Money = Field(default=None, ge=0)
    initial_equity: Money = Field(default=None, ge=0)
    daily_drawdown_limit: Money = Field(default=None, ge=0)
    maximum_drawdown_limit: Money = Field(default=None, ge=0)
    profit_target: Money = Field(default=None, ge=0)
    start_date: date | None = None
    notes: str | None = None

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        if not value.isalpha():
            raise ValueError("currency must be a 3-letter code")
        return value

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("name must not be empty")
        return value


class AccountRead(APIModel):
    """Account representation including derived balance figures.

    ``balance`` and ``equity`` are computed, never stored:

    * ``balance = initial_balance + realized net PnL of closed trades``
    * ``equity = balance`` (unrealized PnL is not tracked without prices)

    Deposits and withdrawals are not modelled in this version.
    """

    account_id: UUID
    name: str
    broker_or_prop_firm: str | None
    platform: str | None
    currency: str | None
    account_type: str
    status: str
    evaluation_stage: str | None
    initial_balance: Money
    initial_equity: Money
    daily_drawdown_limit: Money
    maximum_drawdown_limit: Money
    profit_target: Money
    start_date: date | None
    notes: str | None
    created_at: datetime
    updated_at: datetime

    # Derived values, filled in by the account service.
    balance: Money = None
    equity: Money = None
    realized_pnl: Money = None


class AccountStatsRead(APIModel):
    """Aggregate statistics for one account."""

    account_id: UUID
    total_trades: int
    closed_trades: int
    open_trades: int
    planned_trades: int
    cancelled_trades: int
    trades_with_pnl: int

    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate: Money

    gross_profit: Money
    gross_loss: Money
    net_pnl: Money
    profit_factor: Money
    expectancy: Money

    total_commission: Money
    total_swap: Money
    total_other_fees: Money

    largest_win: Money
    largest_loss: Money
    max_drawdown: Money
    max_drawdown_percentage: Money

    balance: Money
    equity: Money

    first_trade_at: datetime | None
    last_trade_at: datetime | None


class BalanceSnapshotCreate(APIModel):
    """Record an observed balance/equity point."""

    snapshot_time: datetime
    balance: Money = Field(default=None)
    equity: Money = Field(default=None)
    realized_pnl: Money = Field(default=None)
    source: Literal["manual", "import", "broker"] = "manual"
    note: str | None = Field(default=None, max_length=500)


class BalanceSnapshotRead(APIModel):
    snapshot_id: UUID
    account_id: UUID
    snapshot_time: datetime
    balance: Money
    equity: Money
    realized_pnl: Money
    source: str
    note: str | None
    created_at: datetime


class EquityCurvePoint(APIModel):
    timestamp: datetime
    #: Realized equity derived from closed trades, starting at
    #: ``initial_balance`` (or 0 when the account has no initial balance).
    balance: Money
    equity: Money
    cumulative_pnl: Money
    trade_id: UUID | None = None


class EquityCurveRead(APIModel):
    account_id: UUID
    #: "realized" = derived from closed trades; "snapshots" = recorded
    #: balance observations. The two are never mixed silently.
    source: Literal["realized", "snapshots"]
    starting_balance: Money
    points: list[EquityCurvePoint]
