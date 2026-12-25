"""Schemas for trades: creation, updates, closing, and classification.

Cross-field rules are implemented once in
:func:`check_trade_consistency` and reused by the update path, so the API
never stores a trade whose exit data, status, or derived metrics contradict
each other.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from trading_journal.schemas.common import APIModel, Money

TradeDirection = Literal["BUY", "SELL"]
TradeStatus = Literal["planned", "open", "closed", "cancelled"]

#: Absolute tolerance used when a client-supplied derived metric is
#: compared against the server's own computation.
DERIVED_TOLERANCE = Decimal("0.0001")


def compute_net_pnl(
    gross_pnl: Decimal | None,
    commission: Decimal | None,
    swap: Decimal | None,
    other_fees: Decimal | None,
) -> Decimal | None:
    """net = gross + commission + swap + other fees (costs are negative)."""
    if gross_pnl is None:
        return None
    return (
        gross_pnl
        + (commission or Decimal("0"))
        + (swap or Decimal("0"))
        + (other_fees or Decimal("0"))
    )


def compute_reward_risk(
    entry_price: Decimal,
    stop_loss: Decimal | None,
    take_profit: Decimal | None,
) -> Decimal | None:
    """Planned reward-to-risk ratio, when both levels are known."""
    if stop_loss is None or take_profit is None:
        return None
    risk = abs(entry_price - stop_loss)
    if risk == 0:
        return None
    return abs(take_profit - entry_price) / risk


def compute_realized_r(
    net_pnl: Decimal | None,
    initial_risk_amount: Decimal | None,
) -> Decimal | None:
    """Realized R-multiple, only when a positive initial risk exists."""
    if net_pnl is None or initial_risk_amount is None:
        return None
    if initial_risk_amount <= 0:
        return None
    return net_pnl / initial_risk_amount


def check_trade_consistency(
    *,
    status: str,
    entry_time: datetime,
    exit_time: datetime | None,
    exit_price: Decimal | None,
    gross_pnl: Decimal | None = None,
    commission: Decimal | None = None,
    swap: Decimal | None = None,
    other_fees: Decimal | None = None,
    net_pnl: Decimal | None = None,
    initial_risk_amount: Decimal | None = None,
    realized_r_multiple: Decimal | None = None,
    entry_price: Decimal | None = None,
    stop_loss: Decimal | None = None,
    take_profit: Decimal | None = None,
    planned_reward_risk_ratio: Decimal | None = None,
) -> dict[str, Any]:
    """Validate one consistent trade state and return derived values.

    Raises ``ValueError`` with a human readable message when the state is
    contradictory. Returns the derived metrics the server would compute.
    """
    if (exit_time is None) != (exit_price is None):
        raise ValueError(
            "exit_time and exit_price must either both be provided "
            "or both be omitted."
        )

    if status == "closed" and exit_time is None:
        raise ValueError("A closed trade requires exit_time and exit_price.")

    if status in ("planned", "open") and exit_time is not None:
        raise ValueError(
            f"A {status} trade cannot have exit data; use status "
            "'closed' for trades that are already closed."
        )

    if exit_time is not None and exit_time < entry_time:
        raise ValueError("exit_time must not be earlier than entry_time.")

    if status != "closed":
        for field_name, value in (
            ("gross_pnl", gross_pnl),
            ("net_pnl", net_pnl),
            ("realized_r_multiple", realized_r_multiple),
        ):
            if value is not None:
                raise ValueError(
                    f"{field_name} is only allowed on closed trades "
                    f"(current status: {status})."
                )

    computed_net = compute_net_pnl(gross_pnl, commission, swap, other_fees)

    if computed_net is not None and net_pnl is not None and net_pnl != computed_net:
        raise ValueError(
            f"net_pnl ({net_pnl}) does not match gross_pnl plus costs "
            f"({computed_net}). Remove net_pnl or correct the components."
        )

    # The server prefers its own computation when the inputs are present.
    effective_net = computed_net if net_pnl is None else net_pnl
    computed_r = compute_realized_r(effective_net, initial_risk_amount)
    if (
        computed_r is not None
        and realized_r_multiple is not None
        and abs(computed_r - realized_r_multiple) > DERIVED_TOLERANCE
    ):
        raise ValueError(
            f"realized_r_multiple ({realized_r_multiple}) does not match "
            f"net_pnl / initial_risk_amount ({computed_r})."
        )

    computed_rr = None
    if entry_price is not None:
        computed_rr = compute_reward_risk(entry_price, stop_loss, take_profit)
    if (
        computed_rr is not None
        and planned_reward_risk_ratio is not None
        and abs(computed_rr - planned_reward_risk_ratio) > DERIVED_TOLERANCE
    ):
        raise ValueError(
            f"planned_reward_risk_ratio ({planned_reward_risk_ratio}) does "
            f"not match |take_profit - entry| / |entry - stop_loss| "
            f"({computed_rr})."
        )

    return {
        "net_pnl": effective_net,
        "realized_r_multiple": (
            computed_r if realized_r_multiple is None else realized_r_multiple
        ),
        "planned_reward_risk_ratio": (
            computed_rr
            if planned_reward_risk_ratio is None
            else planned_reward_risk_ratio
        ),
    }


def _normalize_tags(values: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for raw in values:
        name = raw.strip()
        if not name:
            raise ValueError("tags must not contain empty values.")
        if len(name) > 60:
            raise ValueError(f"tag {name!r} is longer than 60 characters.")
        seen.setdefault(name.lower(), name)
    return list(seen.values())


class TradeCreate(APIModel):
    """Create a trade."""

    account_id: UUID
    #: Optional client-supplied identifier, used to make imports
    #: idempotent. It must not collide with an existing trade.
    trade_id: UUID | None = None
    symbol: str = Field(min_length=1, max_length=32)
    direction: TradeDirection
    position_size: Decimal = Field(gt=0, le=Decimal("100000000"))
    entry_time: datetime
    entry_price: Decimal = Field(gt=0)

    status: Literal["planned", "open", "closed"] = "open"

    position_id: str | None = Field(default=None, max_length=64)
    market: str | None = Field(default=None, max_length=32)
    setup_name: str | None = Field(default=None, max_length=120)
    strategy_name: str | None = Field(default=None, max_length=120)
    timeframe: str | None = Field(default=None, max_length=16)
    session: str | None = Field(default=None, max_length=32)
    plan_id: UUID | None = None

    stop_loss: Decimal | None = Field(default=None, gt=0)
    take_profit: Decimal | None = Field(default=None, gt=0)
    exit_time: datetime | None = None
    exit_price: Decimal | None = Field(default=None, gt=0)

    contract_size: Decimal | None = Field(default=None, gt=0)
    commission: Decimal | None = None
    swap: Decimal | None = None
    other_fees: Decimal | None = None
    gross_pnl: Decimal | None = None
    net_pnl: Decimal | None = None

    initial_risk_amount: Decimal | None = Field(default=None, ge=0)
    risk_percentage: Decimal | None = Field(default=None, ge=0)
    planned_reward_risk_ratio: Decimal | None = Field(default=None, ge=0)
    realized_r_multiple: Decimal | None = None

    execution_notes: str | None = None
    tags: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("direction", mode="before")
    @classmethod
    def _upper_direction(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("symbol", mode="before")
    @classmethod
    def _strip_symbol(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("tags")
    @classmethod
    def _validate_tags(cls, value: list[str]) -> list[str]:
        return _normalize_tags(value)

    @model_validator(mode="after")
    def _consistency(self) -> "TradeCreate":
        derived = check_trade_consistency(
            status=self.status,
            entry_time=self.entry_time,
            exit_time=self.exit_time,
            exit_price=self.exit_price,
            gross_pnl=self.gross_pnl,
            commission=self.commission,
            swap=self.swap,
            other_fees=self.other_fees,
            net_pnl=self.net_pnl,
            initial_risk_amount=self.initial_risk_amount,
            realized_r_multiple=self.realized_r_multiple,
            entry_price=self.entry_price,
            stop_loss=self.stop_loss,
            take_profit=self.take_profit,
            planned_reward_risk_ratio=self.planned_reward_risk_ratio,
        )
        self.net_pnl = derived["net_pnl"]
        self.realized_r_multiple = derived["realized_r_multiple"]
        self.planned_reward_risk_ratio = derived["planned_reward_risk_ratio"]
        return self


class TradeUpdate(APIModel):
    """Partial update of a trade.

    ``account_id`` and ``status`` are deliberately absent: the account a
    trade belongs to is fixed at creation, and status changes go through
    the dedicated ``/close`` and ``/cancel`` endpoints.
    """

    symbol: str | None = Field(default=None, min_length=1, max_length=32)
    direction: TradeDirection | None = None
    position_size: Decimal | None = Field(default=None, gt=0)
    entry_time: datetime | None = None
    entry_price: Decimal | None = Field(default=None, gt=0)

    position_id: str | None = Field(default=None, max_length=64)
    market: str | None = Field(default=None, max_length=32)
    setup_name: str | None = Field(default=None, max_length=120)
    strategy_name: str | None = Field(default=None, max_length=120)
    timeframe: str | None = Field(default=None, max_length=16)
    session: str | None = Field(default=None, max_length=32)
    plan_id: UUID | None = None

    stop_loss: Decimal | None = Field(default=None, gt=0)
    take_profit: Decimal | None = Field(default=None, gt=0)
    exit_time: datetime | None = None
    exit_price: Decimal | None = Field(default=None, gt=0)

    contract_size: Decimal | None = Field(default=None, gt=0)
    commission: Decimal | None = None
    swap: Decimal | None = None
    other_fees: Decimal | None = None
    gross_pnl: Decimal | None = None
    net_pnl: Decimal | None = None

    initial_risk_amount: Decimal | None = Field(default=None, ge=0)
    risk_percentage: Decimal | None = Field(default=None, ge=0)
    planned_reward_risk_ratio: Decimal | None = Field(default=None, ge=0)
    realized_r_multiple: Decimal | None = None

    execution_notes: str | None = None
    tags: list[str] | None = Field(default=None, max_length=50)

    #: Only ``planned -> open`` is reachable through PATCH; closing and
    #: cancelling have dedicated endpoints (enforced by the service).
    status: Literal["planned", "open", "closed", "cancelled"] | None = None

    @field_validator("direction", mode="before")
    @classmethod
    def _upper_direction(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("symbol", mode="before")
    @classmethod
    def _strip_symbol(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("tags")
    @classmethod
    def _validate_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _normalize_tags(value)


class TradeClose(APIModel):
    """Close an open trade with its exit data."""

    exit_time: datetime
    exit_price: Decimal = Field(gt=0)
    gross_pnl: Decimal | None = None
    commission: Decimal | None = None
    swap: Decimal | None = None
    other_fees: Decimal | None = None
    net_pnl: Decimal | None = None
    initial_risk_amount: Decimal | None = Field(default=None, ge=0)
    execution_notes: str | None = None

    @model_validator(mode="after")
    def _consistency(self) -> "TradeClose":
        derived = check_trade_consistency(
            status="closed",
            entry_time=self.exit_time,
            exit_time=self.exit_time,
            exit_price=self.exit_price,
            gross_pnl=self.gross_pnl,
            commission=self.commission,
            swap=self.swap,
            other_fees=self.other_fees,
            net_pnl=self.net_pnl,
            initial_risk_amount=self.initial_risk_amount,
            realized_r_multiple=None,
        )
        self.net_pnl = derived["net_pnl"]
        return self


class TradeRead(APIModel):
    """Full trade representation."""

    trade_id: UUID
    account_id: UUID
    position_id: str | None
    symbol: str
    market: str | None
    direction: str
    setup_name: str | None
    strategy_name: str | None
    timeframe: str | None
    session: str | None
    plan_id: UUID | None

    position_size: Money
    contract_size: Money

    entry_time: datetime
    entry_price: Money
    stop_loss: Money
    take_profit: Money
    exit_time: datetime | None
    exit_price: Money

    status: str

    gross_pnl: Money
    commission: Money
    swap: Money
    other_fees: Money
    net_pnl: Money

    initial_risk_amount: Money
    risk_percentage: Money
    planned_reward_risk_ratio: Money
    realized_r_multiple: Money

    execution_notes: str | None
    created_at: datetime
    updated_at: datetime

    tags: list[str] = Field(default_factory=list)
    has_journal_entry: bool = False
