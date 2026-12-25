"""Services for trading plans, journal entries, and tags."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from trading_journal.core.errors import ConflictError, NotFoundError
from trading_journal.models import JournalEntry, Tag, Trade, TradingPlan, trade_tags
from trading_journal.models._helpers import utcnow
from trading_journal.schemas.trading_plan import (
    JournalEntryCreate,
    JournalEntryRead,
    JournalEntryUpdate,
    TagRead,
    TradingPlanCreate,
    TradingPlanRead,
    TradingPlanUpdate,
)
from trading_journal.services.mappers import to_journal_read, to_plan_read, to_tag_read


class TradingPlanService:
    """CRUD for trading plans."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_model(self, plan_id: UUID) -> TradingPlan:
        plan = self.session.get(TradingPlan, str(plan_id))
        if plan is None:
            raise NotFoundError(f"Trading plan {plan_id} was not found.")
        return plan

    def create(self, payload: TradingPlanCreate) -> TradingPlanRead:
        plan = TradingPlan(
            plan_id=str(uuid4()),
            name=payload.name,
            description=payload.description,
            markets=list(payload.markets),
            allowed_sessions=list(payload.allowed_sessions),
            setup_criteria=payload.setup_criteria,
            entry_rules=payload.entry_rules,
            exit_rules=payload.exit_rules,
            stop_loss_rules=payload.stop_loss_rules,
            position_sizing_rules=payload.position_sizing_rules,
            risk_per_trade_limit=payload.risk_per_trade_limit,
            daily_loss_limit=payload.daily_loss_limit,
            max_simultaneous_positions=payload.max_simultaneous_positions,
            is_active=payload.is_active,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        self.session.add(plan)
        self.session.flush()
        return to_plan_read(plan)

    def list(self, *, active_only: bool = False) -> list[TradingPlanRead]:
        stmt = select(TradingPlan).order_by(TradingPlan.name, TradingPlan.plan_id)
        if active_only:
            stmt = stmt.where(TradingPlan.is_active.is_(True))
        return [to_plan_read(plan) for plan in self.session.scalars(stmt)]

    def get(self, plan_id: UUID) -> TradingPlanRead:
        return to_plan_read(self.get_model(plan_id))

    def update(
        self, plan_id: UUID, payload: TradingPlanUpdate
    ) -> TradingPlanRead:
        plan = self.get_model(plan_id)
        fields = (
            "name",
            "description",
            "markets",
            "allowed_sessions",
            "setup_criteria",
            "entry_rules",
            "exit_rules",
            "stop_loss_rules",
            "position_sizing_rules",
            "risk_per_trade_limit",
            "daily_loss_limit",
            "max_simultaneous_positions",
            "is_active",
        )
        for field_name in fields:
            if field_name in payload.model_fields_set:
                setattr(plan, field_name, getattr(payload, field_name))

        plan.updated_at = utcnow()
        self.session.flush()
        return to_plan_read(plan)

    def delete(self, plan_id: UUID) -> None:
        """Delete a plan; referenced trades keep their history."""
        plan = self.get_model(plan_id)
        self.session.delete(plan)
        self.session.flush()


class JournalService:
    """One journal entry per trade."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_model(self, entry_id: UUID) -> JournalEntry:
        entry = self.session.get(JournalEntry, str(entry_id))
        if entry is None:
            raise NotFoundError(f"Journal entry {entry_id} was not found.")
        return entry

    def create(self, payload: JournalEntryCreate) -> JournalEntryRead:
        trade = self.session.get(Trade, str(payload.trade_id))
        if trade is None:
            raise NotFoundError(f"Trade {payload.trade_id} was not found.")

        existing = self.session.scalar(
            select(JournalEntry).where(
                JournalEntry.trade_id == str(payload.trade_id)
            )
        )
        if existing is not None:
            raise ConflictError(
                f"Trade {payload.trade_id} already has a journal entry; "
                "update it instead.",
                details={"entry_id": str(existing.entry_id)},
            )

        entry = JournalEntry(
            entry_id=str(uuid4()),
            trade_id=str(payload.trade_id),
            pre_trade_thesis=payload.pre_trade_thesis,
            market_context=payload.market_context,
            entry_rationale=payload.entry_rationale,
            exit_rationale=payload.exit_rationale,
            emotions_before=payload.emotions_before,
            emotions_during=payload.emotions_during,
            discipline_score=payload.discipline_score,
            rule_violations=list(payload.rule_violations),
            lessons_learned=payload.lessons_learned,
            screenshot_reference=payload.screenshot_reference,
            tags=list(payload.tags),
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        self.session.add(entry)
        self.session.flush()
        return to_journal_read(entry)

    def list(self, trade_id: UUID | None = None) -> list[JournalEntryRead]:
        stmt = select(JournalEntry).order_by(
            JournalEntry.created_at, JournalEntry.entry_id
        )
        if trade_id is not None:
            stmt = stmt.where(JournalEntry.trade_id == str(trade_id))
        return [to_journal_read(entry) for entry in self.session.scalars(stmt)]

    def get(self, entry_id: UUID) -> JournalEntryRead:
        return to_journal_read(self.get_model(entry_id))

    def update(
        self, entry_id: UUID, payload: JournalEntryUpdate
    ) -> JournalEntryRead:
        entry = self.get_model(entry_id)
        fields = (
            "pre_trade_thesis",
            "market_context",
            "entry_rationale",
            "exit_rationale",
            "emotions_before",
            "emotions_during",
            "discipline_score",
            "rule_violations",
            "lessons_learned",
            "screenshot_reference",
            "tags",
        )
        for field_name in fields:
            if field_name in payload.model_fields_set:
                setattr(entry, field_name, getattr(payload, field_name))

        entry.updated_at = utcnow()
        self.session.flush()
        return to_journal_read(entry)

    def delete(self, entry_id: UUID) -> None:
        entry = self.get_model(entry_id)
        self.session.delete(entry)
        self.session.flush()


class TagService:
    """Read-only tag listing with usage counts."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self, kind: str | None = None) -> list[TagRead]:
        """List tags (optionally by kind) with their trade counts."""
        stmt = select(Tag).order_by(Tag.kind, Tag.name)
        if kind:
            stmt = stmt.where(Tag.kind == kind)

        tags = list(self.session.scalars(stmt))
        counts = self._counts()

        return [
            to_tag_read(tag, counts.get(str(tag.tag_id), 0)) for tag in tags
        ]

    def _counts(self) -> dict[str, int]:
        """Number of trades referencing each tag."""
        rows = self.session.execute(
            select(trade_tags.c.tag_id, func.count())
            .group_by(trade_tags.c.tag_id)
        )
        return {str(tag_id): int(total) for tag_id, total in rows}
