"""Schemas for trading plans and journal entries."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from trading_journal.schemas.common import APIModel, Money


class TradingPlanCreate(APIModel):
    """Create a trading plan / strategy definition."""

    name: str = Field(min_length=1, max_length=160)
    description: str | None = None

    markets: list[str] = Field(default_factory=list, max_length=50)
    allowed_sessions: list[str] = Field(default_factory=list, max_length=50)

    setup_criteria: str | None = None
    entry_rules: str | None = None
    exit_rules: str | None = None
    stop_loss_rules: str | None = None
    position_sizing_rules: str | None = None

    #: Percent of the reference balance risked per trade.
    risk_per_trade_limit: Decimal | None = Field(default=None, ge=0)
    #: Percent of the reference balance that may be lost per day.
    daily_loss_limit: Decimal | None = Field(default=None, ge=0)
    max_simultaneous_positions: int | None = Field(default=None, ge=1)

    is_active: bool = True

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be empty")
        return value

    @field_validator("markets", "allowed_sessions")
    @classmethod
    def _strip_list(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            item = item.strip()
            if item:
                cleaned.append(item)
        return list(dict.fromkeys(cleaned))


class TradingPlanUpdate(APIModel):
    """Partial update of a trading plan."""

    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None
    markets: list[str] | None = Field(default=None, max_length=50)
    allowed_sessions: list[str] | None = Field(default=None, max_length=50)
    setup_criteria: str | None = None
    entry_rules: str | None = None
    exit_rules: str | None = None
    stop_loss_rules: str | None = None
    position_sizing_rules: str | None = None
    risk_per_trade_limit: Decimal | None = Field(default=None, ge=0)
    daily_loss_limit: Decimal | None = Field(default=None, ge=0)
    max_simultaneous_positions: int | None = Field(default=None, ge=1)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("name must not be empty")
        return value

    @field_validator("markets", "allowed_sessions")
    @classmethod
    def _strip_list(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [item.strip() for item in value if item.strip()]
        return list(dict.fromkeys(cleaned))


class TradingPlanRead(APIModel):
    plan_id: UUID
    name: str
    description: str | None
    markets: list[str]
    allowed_sessions: list[str]
    setup_criteria: str | None
    entry_rules: str | None
    exit_rules: str | None
    stop_loss_rules: str | None
    position_sizing_rules: str | None
    risk_per_trade_limit: Money
    daily_loss_limit: Money
    max_simultaneous_positions: int | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class JournalEntryCreate(APIModel):
    """Record qualitative notes for one trade."""

    trade_id: UUID
    pre_trade_thesis: str | None = None
    market_context: str | None = None
    entry_rationale: str | None = None
    exit_rationale: str | None = None
    emotions_before: str | None = None
    emotions_during: str | None = None
    discipline_score: int | None = Field(default=None, ge=1, le=5)
    rule_violations: list[str] = Field(default_factory=list, max_length=50)
    lessons_learned: str | None = None
    screenshot_reference: str | None = Field(default=None, max_length=512)
    tags: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("rule_violations", "tags")
    @classmethod
    def _clean_list(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            item = item.strip()
            if item:
                cleaned.append(item)
        return list(dict.fromkeys(cleaned))

    @model_validator(mode="after")
    def _at_least_one_field(self) -> "JournalEntryCreate":
        payload = self.model_dump(exclude={"trade_id"}, exclude_none=True)
        if not payload or all(
            value in ([],) for value in payload.values()
        ):
            raise ValueError(
                "Provide at least one journal field besides trade_id."
            )
        return self


class JournalEntryUpdate(APIModel):
    """Partial update of a journal entry."""

    pre_trade_thesis: str | None = None
    market_context: str | None = None
    entry_rationale: str | None = None
    exit_rationale: str | None = None
    emotions_before: str | None = None
    emotions_during: str | None = None
    discipline_score: int | None = Field(default=None, ge=1, le=5)
    rule_violations: list[str] | None = Field(default=None, max_length=50)
    lessons_learned: str | None = None
    screenshot_reference: str | None = Field(default=None, max_length=512)
    tags: list[str] | None = Field(default=None, max_length=50)

    @field_validator("rule_violations", "tags")
    @classmethod
    def _clean_list(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [item.strip() for item in value if item.strip()]
        return list(dict.fromkeys(cleaned))


class JournalEntryRead(APIModel):
    entry_id: UUID
    trade_id: UUID
    pre_trade_thesis: str | None
    market_context: str | None
    entry_rationale: str | None
    exit_rationale: str | None
    emotions_before: str | None
    emotions_during: str | None
    discipline_score: int | None
    rule_violations: list[str]
    lessons_learned: str | None
    screenshot_reference: str | None
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class TagRead(APIModel):
    tag_id: UUID
    name: str
    kind: Literal[
        "setup", "strategy", "session", "market_condition", "mistake", "custom"
    ]
    trade_count: int = 0
    created_at: datetime
