"""ORM to API schema conversions."""

from __future__ import annotations

import json
from decimal import Decimal

from trading_journal.analytics.calculations import TradeRow
from trading_journal.models import (
    Account,
    AccountSnapshot,
    JournalEntry,
    Tag,
    Trade,
    TradingPlan,
)
from trading_journal.schemas.account import (
    AccountRead,
    BalanceSnapshotRead,
)
from trading_journal.schemas.trade import TradeRead
from trading_journal.schemas.trading_plan import (
    JournalEntryRead,
    TagRead,
    TradingPlanRead,
)

ZERO = Decimal("0")


def _json_list(value: object) -> list[str]:
    """Read a JSON list column, tolerating legacy text rows."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except (TypeError, ValueError):
            return []
        if isinstance(parsed, list):
            return [str(item) for item in parsed]
    return []


def to_trade_row(trade: Trade) -> TradeRow:
    """Project a trade onto the analytics input structure."""
    return TradeRow(
        trade_id=trade.trade_id,
        entry_time=trade.entry_time,  # type: ignore[arg-type]
        exit_time=trade.exit_time,  # type: ignore[arg-type]
        net_pnl=trade.net_pnl,
        gross_pnl=trade.gross_pnl,
        commission=trade.commission,
        swap=trade.swap,
        other_fees=trade.other_fees,
        initial_risk_amount=trade.initial_risk_amount,
        realized_r_multiple=trade.realized_r_multiple,
        planned_reward_risk_ratio=trade.planned_reward_risk_ratio,
    )


def to_trade_read(trade: Trade) -> TradeRead:
    """Convert a trade row into its API representation."""
    return TradeRead(
        trade_id=trade.trade_id,
        account_id=trade.account_id,
        position_id=trade.position_id,
        symbol=trade.symbol,
        market=trade.market,
        direction=trade.direction,
        setup_name=trade.setup_name,
        strategy_name=trade.strategy_name,
        timeframe=trade.timeframe,
        session=trade.session,
        plan_id=trade.plan_id,
        position_size=trade.volume,
        contract_size=trade.contract_size,
        entry_time=trade.entry_time,  # type: ignore[arg-type]
        entry_price=trade.entry_price,
        stop_loss=trade.stop_loss,
        take_profit=trade.take_profit,
        exit_time=trade.exit_time,  # type: ignore[arg-type]
        exit_price=trade.exit_price,
        status=trade.status,
        gross_pnl=trade.gross_pnl,
        commission=trade.commission,
        swap=trade.swap,
        other_fees=trade.other_fees,
        net_pnl=trade.net_pnl,
        initial_risk_amount=trade.initial_risk_amount,
        risk_percentage=trade.risk_percentage,
        planned_reward_risk_ratio=trade.planned_reward_risk_ratio,
        realized_r_multiple=trade.realized_r_multiple,
        execution_notes=trade.execution_notes,
        created_at=trade.created_at,  # type: ignore[arg-type]
        updated_at=trade.updated_at,  # type: ignore[arg-type]
        tags=[tag.name for tag in trade.tags],
        has_journal_entry=trade.journal_entry is not None,
    )


def to_account_read(
    account: Account,
    *,
    balance: Decimal | None,
    equity: Decimal | None,
    realized_pnl: Decimal | None,
) -> AccountRead:
    """Convert an account row plus its derived figures."""
    return AccountRead(
        account_id=account.account_id,
        name=account.name,
        broker_or_prop_firm=account.broker,
        platform=account.platform,
        currency=account.currency,
        account_type=account.account_type,
        status=account.status,
        evaluation_stage=account.evaluation_stage,
        initial_balance=account.initial_balance,
        initial_equity=account.initial_equity,
        daily_drawdown_limit=account.daily_drawdown_limit,
        maximum_drawdown_limit=account.maximum_drawdown_limit,
        profit_target=account.profit_target,
        start_date=account.start_date,
        notes=account.notes,
        created_at=account.created_at,  # type: ignore[arg-type]
        updated_at=account.updated_at,  # type: ignore[arg-type]
        balance=balance,
        equity=equity,
        realized_pnl=realized_pnl,
    )


def to_plan_read(plan: TradingPlan) -> TradingPlanRead:
    """Convert a trading plan row."""
    return TradingPlanRead(
        plan_id=plan.plan_id,
        name=plan.name,
        description=plan.description,
        markets=list(plan.markets or []),
        allowed_sessions=list(plan.allowed_sessions or []),
        setup_criteria=plan.setup_criteria,
        entry_rules=plan.entry_rules,
        exit_rules=plan.exit_rules,
        stop_loss_rules=plan.stop_loss_rules,
        position_sizing_rules=plan.position_sizing_rules,
        risk_per_trade_limit=plan.risk_per_trade_limit,
        daily_loss_limit=plan.daily_loss_limit,
        max_simultaneous_positions=plan.max_simultaneous_positions,
        is_active=bool(plan.is_active),
        created_at=plan.created_at,  # type: ignore[arg-type]
        updated_at=plan.updated_at,  # type: ignore[arg-type]
    )


def to_journal_read(entry: JournalEntry) -> JournalEntryRead:
    """Convert a journal entry row."""
    return JournalEntryRead(
        entry_id=entry.entry_id,
        trade_id=entry.trade_id,
        pre_trade_thesis=entry.pre_trade_thesis,
        market_context=entry.market_context,
        entry_rationale=entry.entry_rationale,
        exit_rationale=entry.exit_rationale,
        emotions_before=entry.emotions_before,
        emotions_during=entry.emotions_during,
        discipline_score=entry.discipline_score,
        rule_violations=_json_list(entry.rule_violations),
        lessons_learned=entry.lessons_learned,
        screenshot_reference=entry.screenshot_reference,
        tags=_json_list(entry.tags),
        created_at=entry.created_at,  # type: ignore[arg-type]
        updated_at=entry.updated_at,  # type: ignore[arg-type]
    )


def to_snapshot_read(snapshot: AccountSnapshot) -> BalanceSnapshotRead:
    """Convert a balance snapshot row."""
    return BalanceSnapshotRead(
        snapshot_id=snapshot.snapshot_id,
        account_id=snapshot.account_id,
        snapshot_time=snapshot.snapshot_time,  # type: ignore[arg-type]
        balance=snapshot.balance,
        equity=snapshot.equity,
        realized_pnl=snapshot.realized_pnl,
        source=snapshot.source,
        note=snapshot.note,
        created_at=snapshot.created_at,  # type: ignore[arg-type]
    )


def to_tag_read(tag: Tag, trade_count: int) -> TagRead:
    """Convert a tag row with its trade count."""
    return TagRead(
        tag_id=tag.tag_id,
        name=tag.name,
        kind=tag.kind,
        trade_count=trade_count,
        created_at=tag.created_at,  # type: ignore[arg-type]
    )


def realized_pnl_of(trades: list[Trade]) -> Decimal:
    """Sum of net P&L across closed trades with a known result."""
    return sum(
        (trade.net_pnl for trade in trades if trade.net_pnl is not None),
        ZERO,
    )
