"""Trade services: CRUD, filtering, state transitions, derived metrics.

State machine (enforced here, never in route handlers)::

    planned -> open      (PATCH {"status": "open"})
    planned -> cancelled (POST /trades/{id}/cancel)
    open    -> closed    (POST /trades/{id}/close)
    open    -> cancelled (POST /trades/{id}/cancel)
    closed, cancelled    (terminal)

``close`` and ``cancel`` refuse to run twice. Deleting an open or closed
trade requires ``force=true``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from trading_journal.core.errors import ConflictError, NotFoundError, ValidationError
from trading_journal.models import Account, Tag, Trade, TradingPlan
from trading_journal.models._helpers import utcnow
from trading_journal.schemas.trade import (
    DERIVED_TOLERANCE,
    TradeClose,
    TradeCreate,
    TradeRead,
    TradeUpdate,
    check_trade_consistency,
)
from trading_journal.services.account_service import AccountService
from trading_journal.services.mappers import to_trade_read
from trading_journal.utils.dates import parse_start_end

ZERO = Decimal("0")

#: Inputs that determine the realized R-multiple.
_RISK_INPUTS = frozenset(
    {
        "net_pnl",
        "gross_pnl",
        "commission",
        "swap",
        "other_fees",
        "initial_risk_amount",
        "realized_r_multiple",
    }
)

#: Inputs that determine the planned reward-to-risk ratio.
_REWARD_INPUTS = frozenset(
    {
        "entry_price",
        "stop_loss",
        "take_profit",
        "planned_reward_risk_ratio",
    }
)

#: Inputs that determine net P&L.
_PNL_INPUTS = frozenset({"gross_pnl", "commission", "swap", "other_fees"})

#: Schema field -> ORM column for the fields a client may write.
FIELD_MAP: dict[str, str] = {
    "symbol": "symbol",
    "direction": "direction",
    "position_size": "volume",
    "entry_time": "entry_time",
    "entry_price": "entry_price",
    "position_id": "position_id",
    "market": "market",
    "setup_name": "setup_name",
    "strategy_name": "strategy_name",
    "timeframe": "timeframe",
    "session": "session",
    "plan_id": "plan_id",
    "stop_loss": "stop_loss",
    "take_profit": "take_profit",
    "exit_time": "exit_time",
    "exit_price": "exit_price",
    "contract_size": "contract_size",
    "commission": "commission",
    "swap": "swap",
    "other_fees": "other_fees",
    "gross_pnl": "gross_pnl",
    "net_pnl": "net_pnl",
    "initial_risk_amount": "initial_risk_amount",
    "risk_percentage": "risk_percentage",
    "planned_reward_risk_ratio": "planned_reward_risk_ratio",
    "realized_r_multiple": "realized_r_multiple",
    "execution_notes": "execution_notes",
}


@dataclass
class TradeFilters:
    """Validated list-query parameters."""

    account_id: UUID | None = None
    symbol: str | None = None
    direction: str | None = None
    status: str | None = None
    strategy_name: str | None = None
    setup_name: str | None = None
    session: str | None = None
    market: str | None = None
    plan_id: UUID | None = None
    tag: str | None = None
    start: str | None = None
    end: str | None = None
    profitable: bool | None = None
    rule_violation: bool | None = None
    min_net_pnl: Decimal | None = None
    max_net_pnl: Decimal | None = None
    page: int = 1
    page_size: int = 50


def _has_rule_violation(trade: Trade) -> bool:
    entry = trade.journal_entry
    if entry is None:
        return False
    violations = entry.rule_violations
    if isinstance(violations, list):
        return len(violations) > 0
    return bool(violations)


class TradeService:
    """Application service for trades."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.accounts = AccountService(session)

    # --- lookup ---------------------------------------------------------

    def get_model(self, trade_id: UUID) -> Trade:
        """Return the trade row or raise a 404."""
        trade = self.session.get(Trade, str(trade_id))
        if trade is None:
            raise NotFoundError(f"Trade {trade_id} was not found.")
        return trade

    def _get_plan(self, plan_id: UUID) -> TradingPlan:
        plan = self.session.get(TradingPlan, str(plan_id))
        if plan is None:
            raise NotFoundError(f"Trading plan {plan_id} was not found.")
        return plan

    def get(self, trade_id: UUID) -> TradeRead:
        """One trade."""
        return to_trade_read(self.get_model(trade_id))

    # --- listing --------------------------------------------------------

    def list(self, filters: TradeFilters) -> tuple[list[TradeRead], int]:
        """Filtered, sorted, paginated trades.

        SQL handles the fields it can compare safely (identifiers, text,
        timestamps). Monetary predicates are applied in Python because
        SQLite stores money as decimal text, where lexicographic
        comparison would be wrong.
        """
        start, end = parse_start_end(filters.start, filters.end)

        stmt = select(Trade)

        if filters.account_id is not None:
            stmt = stmt.where(Trade.account_id == str(filters.account_id))
        if filters.symbol:
            stmt = stmt.where(
                func.upper(Trade.symbol) == filters.symbol.upper()
            )
        if filters.direction:
            stmt = stmt.where(Trade.direction == filters.direction.upper())
        if filters.status:
            stmt = stmt.where(Trade.status == filters.status.lower())
        if filters.strategy_name:
            stmt = stmt.where(
                func.lower(Trade.strategy_name)
                == filters.strategy_name.lower()
            )
        if filters.setup_name:
            stmt = stmt.where(
                func.lower(Trade.setup_name) == filters.setup_name.lower()
            )
        if filters.session:
            stmt = stmt.where(
                func.lower(Trade.session) == filters.session.lower()
            )
        if filters.market:
            stmt = stmt.where(func.lower(Trade.market) == filters.market.lower())
        if filters.plan_id is not None:
            stmt = stmt.where(Trade.plan_id == str(filters.plan_id))
        if filters.tag:
            stmt = stmt.where(
                Trade.tags.any(func.lower(Tag.name) == filters.tag.lower())
            )
        if start is not None:
            stmt = stmt.where(Trade.entry_time >= start)
        if end is not None:
            stmt = stmt.where(Trade.entry_time < end)

        trades = list(self.session.scalars(stmt).unique())

        matched = [
            trade
            for trade in trades
            if self._matches_in_memory(trade, filters)
        ]
        matched.sort(
            key=lambda trade: (trade.entry_time, str(trade.trade_id)),
            reverse=True,
        )

        total = len(matched)
        offset = (filters.page - 1) * filters.page_size
        page_items = matched[offset : offset + filters.page_size]

        return [to_trade_read(trade) for trade in page_items], total

    @staticmethod
    def _matches_in_memory(trade: Trade, filters: TradeFilters) -> bool:
        """Predicates that cannot be pushed down to SQLite."""
        if filters.profitable is not None:
            if trade.net_pnl is None:
                return False
            if filters.profitable and trade.net_pnl <= ZERO:
                return False
            if not filters.profitable and trade.net_pnl >= ZERO:
                return False

        if filters.min_net_pnl is not None:
            if trade.net_pnl is None or trade.net_pnl < filters.min_net_pnl:
                return False

        if filters.max_net_pnl is not None:
            if trade.net_pnl is None or trade.net_pnl > filters.max_net_pnl:
                return False

        if filters.rule_violation is not None:
            if _has_rule_violation(trade) != filters.rule_violation:
                return False

        return True

    # --- create ---------------------------------------------------------

    def create(self, payload: TradeCreate) -> TradeRead:
        """Validate and store a new trade."""
        account = self.accounts.get_model(payload.account_id)

        if account.status == "closed":
            raise ConflictError(
                "This account is closed; new trades cannot be added to it."
            )

        if payload.plan_id is not None:
            self._get_plan(payload.plan_id)

        derived = self._checked(
            status=payload.status,
            entry_time=payload.entry_time,
            exit_time=payload.exit_time,
            exit_price=payload.exit_price,
            gross_pnl=payload.gross_pnl,
            commission=payload.commission,
            swap=payload.swap,
            other_fees=payload.other_fees,
            net_pnl=payload.net_pnl,
            initial_risk_amount=payload.initial_risk_amount,
            realized_r_multiple=payload.realized_r_multiple,
            entry_price=payload.entry_price,
            stop_loss=payload.stop_loss,
            take_profit=payload.take_profit,
            planned_reward_risk_ratio=payload.planned_reward_risk_ratio,
        )

        risk_percentage = self._resolve_risk_percentage(
            supplied=payload.risk_percentage,
            risk_amount=payload.initial_risk_amount,
            account=account,
        )

        if payload.trade_id is not None:
            trade_id = str(payload.trade_id)
            if self.session.get(Trade, trade_id) is not None:
                raise ConflictError(
                    f"Trade {trade_id} already exists.",
                    details={"trade_id": trade_id},
                )
        else:
            trade_id = str(uuid4())

        trade = Trade(
            trade_id=trade_id,
            account_id=str(payload.account_id),
            position_id=payload.position_id,
            symbol=payload.symbol,
            market=payload.market,
            direction=payload.direction,
            setup_name=payload.setup_name,
            strategy_name=payload.strategy_name,
            timeframe=payload.timeframe,
            session=payload.session,
            plan_id=str(payload.plan_id) if payload.plan_id else None,
            volume=payload.position_size,
            contract_size=payload.contract_size,
            entry_time=payload.entry_time,
            entry_price=payload.entry_price,
            stop_loss=payload.stop_loss,
            take_profit=payload.take_profit,
            exit_time=payload.exit_time,
            exit_price=payload.exit_price,
            status=payload.status,
            gross_pnl=payload.gross_pnl,
            reported_profit=payload.gross_pnl,
            commission=payload.commission,
            swap=payload.swap,
            other_fees=payload.other_fees,
            net_pnl=derived["net_pnl"],
            initial_risk_amount=payload.initial_risk_amount,
            realized_r_multiple=derived["realized_r_multiple"],
            risk_percentage=risk_percentage,
            planned_reward_risk_ratio=derived["planned_reward_risk_ratio"],
            execution_notes=payload.execution_notes,
            created_at=utcnow(),
            updated_at=utcnow(),
        )

        self.session.add(trade)
        self.session.flush()
        self._sync_tags(trade, payload.tags)
        self.session.flush()

        return to_trade_read(trade)

    # --- update ---------------------------------------------------------

    def update(self, trade_id: UUID, payload: TradeUpdate) -> TradeRead:
        """Apply a partial update, re-validating the merged state."""
        trade = self.get_model(trade_id)

        status_changed = (
            "status" in payload.model_fields_set and payload.status is not None
        )
        if status_changed:
            # Only planned -> open is reachable through PATCH; closing and
            # cancelling have dedicated endpoints.
            self._transition(trade, str(payload.status))

        if "plan_id" in payload.model_fields_set and payload.plan_id is not None:
            self._get_plan(payload.plan_id)

        account = self.accounts.get_model(UUID(str(trade.account_id)))

        effective: dict[str, object] = self._current_values(trade)
        for field_name in FIELD_MAP:
            if field_name in payload.model_fields_set:
                effective[field_name] = getattr(payload, field_name)

        # Derived values are recomputed whenever their inputs change, so a
        # stale metric can never disagree with the new state.
        if payload.model_fields_set & _PNL_INPUTS:
            if "net_pnl" not in payload.model_fields_set:
                effective["net_pnl"] = None
        if payload.model_fields_set & _RISK_INPUTS:
            if "realized_r_multiple" not in payload.model_fields_set:
                effective["realized_r_multiple"] = None
        if payload.model_fields_set & _REWARD_INPUTS:
            if "planned_reward_risk_ratio" not in payload.model_fields_set:
                effective["planned_reward_risk_ratio"] = None

        derived = self._checked(
            status=str(effective["status"]),
            entry_time=effective["entry_time"],  # type: ignore[arg-type]
            exit_time=effective["exit_time"],  # type: ignore[arg-type]
            exit_price=effective["exit_price"],  # type: ignore[arg-type]
            gross_pnl=effective["gross_pnl"],  # type: ignore[arg-type]
            commission=effective["commission"],  # type: ignore[arg-type]
            swap=effective["swap"],  # type: ignore[arg-type]
            other_fees=effective["other_fees"],  # type: ignore[arg-type]
            net_pnl=effective["net_pnl"],  # type: ignore[arg-type]
            initial_risk_amount=effective["initial_risk_amount"],  # type: ignore[arg-type]
            realized_r_multiple=effective["realized_r_multiple"],  # type: ignore[arg-type]
            entry_price=effective["entry_price"],  # type: ignore[arg-type]
            stop_loss=effective["stop_loss"],  # type: ignore[arg-type]
            take_profit=effective["take_profit"],  # type: ignore[arg-type]
            planned_reward_risk_ratio=effective["planned_reward_risk_ratio"],  # type: ignore[arg-type]
        )
        effective.update(derived)

        effective["risk_percentage"] = self._risk_percentage_for_update(
            payload=payload,
            effective=effective,
            trade=trade,
            account=account,
        )

        for field_name, column in FIELD_MAP.items():
            setattr(trade, column, effective[field_name])

        if effective.get("gross_pnl") is not None:
            # Keep the legacy desktop column in sync for its own metrics.
            trade.reported_profit = effective["gross_pnl"]  # type: ignore[assignment]

        if payload.tags is not None:
            self._sync_tags(trade, payload.tags)

        trade.updated_at = utcnow()
        self.session.flush()

        return to_trade_read(trade)

    @staticmethod
    def _current_values(trade: Trade) -> dict[str, object]:
        """Schema-shaped snapshot of a stored trade.

        Every field of :data:`FIELD_MAP` must be present, otherwise an
        update would silently drop the columns it does not mention.
        """
        return {
            "symbol": trade.symbol,
            "direction": trade.direction,
            "position_size": trade.volume,
            "entry_time": trade.entry_time,
            "entry_price": trade.entry_price,
            "position_id": trade.position_id,
            "market": trade.market,
            "setup_name": trade.setup_name,
            "strategy_name": trade.strategy_name,
            "timeframe": trade.timeframe,
            "session": trade.session,
            "plan_id": trade.plan_id,
            "status": trade.status,
            "stop_loss": trade.stop_loss,
            "take_profit": trade.take_profit,
            "exit_time": trade.exit_time,
            "exit_price": trade.exit_price,
            "contract_size": trade.contract_size,
            "commission": trade.commission,
            "swap": trade.swap,
            "other_fees": trade.other_fees,
            "gross_pnl": trade.gross_pnl,
            "net_pnl": trade.net_pnl,
            "initial_risk_amount": trade.initial_risk_amount,
            "risk_percentage": trade.risk_percentage,
            "planned_reward_risk_ratio": trade.planned_reward_risk_ratio,
            "realized_r_multiple": trade.realized_r_multiple,
            "execution_notes": trade.execution_notes,
        }

    def _transition(self, trade: Trade, target: str) -> None:
        """Allow only the planned -> open transition through PATCH."""
        allowed = {("planned", "open")}
        pair = (trade.status, target)

        if pair in allowed:
            trade.status = target
            return

        if target == "closed":
            raise ConflictError(
                "Use POST /api/v1/trades/{trade_id}/close to close a trade.",
                details={"status": trade.status},
            )
        if target == "cancelled":
            raise ConflictError(
                "Use POST /api/v1/trades/{trade_id}/cancel to cancel a trade.",
                details={"status": trade.status},
            )
        raise ConflictError(
            f"Invalid status transition {trade.status!r} -> {target!r}.",
            details={"from": trade.status, "to": target},
        )

    # --- lifecycle ------------------------------------------------------

    def close(self, trade_id: UUID, payload: TradeClose) -> TradeRead:
        """Close an open trade with its exit data."""
        trade = self.get_model(trade_id)

        if trade.status == "closed":
            raise ConflictError(
                f"Trade {trade_id} is already closed; correcting a closed "
                "trade is done with PATCH, not /close.",
                details={"status": trade.status},
            )
        if trade.status == "cancelled":
            raise ConflictError(
                "A cancelled trade cannot be closed.",
                details={"status": trade.status},
            )
        if trade.status == "planned":
            raise ConflictError(
                "A planned trade must be opened first "
                '(PATCH {"status": "open"}).',
                details={"status": trade.status},
            )

        effective = self._current_values(trade)
        for field_name in (
            "exit_time",
            "exit_price",
            "gross_pnl",
            "commission",
            "swap",
            "other_fees",
            "net_pnl",
            "initial_risk_amount",
            "execution_notes",
        ):
            if field_name in payload.model_fields_set:
                effective[field_name] = getattr(payload, field_name)

        # Closing realizes the result, so net P&L and the R-multiple are
        # recomputed from the final numbers rather than kept from an
        # earlier state.
        effective["realized_r_multiple"] = None
        if payload.model_fields_set & _PNL_INPUTS:
            if "net_pnl" not in payload.model_fields_set:
                effective["net_pnl"] = None

        derived = self._checked(
            status="closed",
            entry_time=effective["entry_time"],  # type: ignore[arg-type]
            exit_time=effective["exit_time"],  # type: ignore[arg-type]
            exit_price=effective["exit_price"],  # type: ignore[arg-type]
            gross_pnl=effective["gross_pnl"],  # type: ignore[arg-type]
            commission=effective["commission"],  # type: ignore[arg-type]
            swap=effective["swap"],  # type: ignore[arg-type]
            other_fees=effective["other_fees"],  # type: ignore[arg-type]
            net_pnl=effective["net_pnl"],  # type: ignore[arg-type]
            initial_risk_amount=effective["initial_risk_amount"],  # type: ignore[arg-type]
            realized_r_multiple=effective.get("realized_r_multiple"),  # type: ignore[arg-type]
            entry_price=effective["entry_price"],  # type: ignore[arg-type]
            stop_loss=effective["stop_loss"],  # type: ignore[arg-type]
            take_profit=effective["take_profit"],  # type: ignore[arg-type]
            planned_reward_risk_ratio=effective["planned_reward_risk_ratio"],  # type: ignore[arg-type]
        )
        effective.update(derived)

        account = self.accounts.get_model(UUID(str(trade.account_id)))
        if "initial_risk_amount" in payload.model_fields_set:
            effective["risk_percentage"] = self._resolve_risk_percentage(
                supplied=None,
                risk_amount=effective.get("initial_risk_amount"),  # type: ignore[arg-type]
                account=account,
            )

        trade.status = "closed"
        for field_name, column in FIELD_MAP.items():
            setattr(trade, column, effective[field_name])
        if effective.get("gross_pnl") is not None:
            trade.reported_profit = effective["gross_pnl"]  # type: ignore[assignment]
        trade.updated_at = utcnow()
        self.session.flush()

        return to_trade_read(trade)

    def cancel(self, trade_id: UUID, reason: str | None = None) -> TradeRead:
        """Cancel a planned or open trade."""
        trade = self.get_model(trade_id)

        if trade.status in ("cancelled", "closed"):
            raise ConflictError(
                f"A {trade.status} trade cannot be cancelled.",
                details={"status": trade.status},
            )

        trade.status = "cancelled"
        if reason:
            note = reason.strip()
            trade.execution_notes = (
                f"{trade.execution_notes}\nCancelled: {note}".strip()
                if trade.execution_notes
                else f"Cancelled: {note}"
            )
        trade.updated_at = utcnow()
        self.session.flush()

        return to_trade_read(trade)

    def delete(self, trade_id: UUID, *, force: bool = False) -> None:
        """Delete a trade; live or realized trades need ``force=true``."""
        trade = self.get_model(trade_id)

        if trade.status in ("open", "closed") and not force:
            raise ConflictError(
                f"A {trade.status} trade cannot be deleted without "
                "force=true; cancelling or correcting it keeps a clearer "
                "audit trail.",
                details={"status": trade.status},
            )

        self.session.delete(trade)
        self.session.flush()

    # --- helpers --------------------------------------------------------

    @staticmethod
    def _checked(**kwargs: object) -> dict[str, object]:
        """Run the shared consistency rules as a 422 instead of a 500."""
        try:
            return check_trade_consistency(**kwargs)  # type: ignore[arg-type]
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    def _risk_percentage_for_update(
        self,
        *,
        payload: TradeUpdate,
        effective: dict[str, object],
        trade: Trade,
        account: Account,
    ) -> Decimal | None:
        """Validate or recompute risk percentage during an update.

        An explicitly supplied value is validated against the computed one;
        otherwise it is recomputed, falling back to the stored value when
        the account has no reference balance to divide by.
        """
        risk_amount = effective.get("initial_risk_amount")  # type: ignore[assignment]
        explicitly_set = "risk_percentage" in payload.model_fields_set
        supplied = payload.risk_percentage if explicitly_set else None

        resolved = self._resolve_risk_percentage(
            supplied=supplied,
            risk_amount=risk_amount,
            account=account,
        )
        if resolved is not None:
            return resolved
        if explicitly_set:
            return None
        if "initial_risk_amount" in payload.model_fields_set:
            # The old percentage referred to a different risk amount.
            return None
        return trade.risk_percentage  # type: ignore[return-value]

    def _resolve_risk_percentage(
        self,
        *,
        supplied: Decimal | None,
        risk_amount: Decimal | None,
        account: Account,
    ) -> Decimal | None:
        """Validate or derive risk as a percentage of the balance."""
        _, _, realized = self.accounts.derived_figures(account)

        computed: Decimal | None = None
        if risk_amount is not None and account.initial_balance is not None:
            balance = account.initial_balance + realized
            if balance > ZERO:
                computed = (risk_amount / balance) * Decimal("100")

        if supplied is not None:
            if (
                computed is not None
                and abs(computed - supplied) > DERIVED_TOLERANCE
            ):
                raise ValidationError(
                    f"risk_percentage ({supplied}) does not match "
                    f"initial_risk_amount / balance ({computed}).",
                    details={"computed": str(computed)},
                )
            return supplied

        return computed

    def _sync_tags(self, trade: Trade, names: Iterable[str]) -> None:
        """Attach normalized tags, creating missing ones."""
        requested = list(names)
        if not requested:
            trade.tags = []
            return

        resolved: list[Tag] = []
        for name in requested:
            tag = self.session.scalar(
                select(Tag).where(
                    func.lower(Tag.name) == name.lower(),
                    Tag.kind == "custom",
                )
            )
            if tag is None:
                tag = Tag(
                    tag_id=str(uuid4()),
                    name=name,
                    kind="custom",
                    created_at=utcnow(),
                )
                self.session.add(tag)
            resolved.append(tag)

        trade.tags = resolved
        self.session.flush()
