"""Account services: CRUD, derived balances, statistics, equity history.

Balance policy (documented in the README):

* ``realized_pnl`` = sum of net P&L over closed trades;
* ``balance`` = ``initial_balance + realized_pnl`` when an initial balance
  is known, otherwise ``None`` (unknown, not zero);
* ``equity`` = ``balance``, because unrealized P&L is not tracked without
  market prices;
* deposits and withdrawals are not modelled in this version.

Historical balances come only from explicit snapshots - changing an
account's configuration never rewrites recorded history.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from trading_journal.analytics.calculations import (
    build_equity_curve,
    max_drawdown,
    summarize,
)
from trading_journal.core.errors import NotFoundError, ValidationError
from trading_journal.models import Account, AccountSnapshot, Trade
from trading_journal.schemas.account import (
    AccountCreate,
    AccountRead,
    AccountStatsRead,
    AccountUpdate,
    BalanceSnapshotCreate,
    BalanceSnapshotRead,
    EquityCurvePoint,
    EquityCurveRead,
)
from trading_journal.services.mappers import (
    realized_pnl_of,
    to_account_read,
    to_snapshot_read,
    to_trade_row,
)
from trading_journal.utils.dates import ensure_utc

ZERO = Decimal("0")


class AccountService:
    """Application service for trading accounts."""

    def __init__(self, session: Session) -> None:
        self.session = session

    # --- lookup ---------------------------------------------------------

    def get_model(self, account_id: UUID) -> Account:
        """Return the account row or raise a 404."""
        account = self.session.get(Account, str(account_id))
        if account is None:
            raise NotFoundError(f"Account {account_id} was not found.")
        return account

    def trades_for(
        self,
        account_id: UUID,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[Trade]:
        """All trades of an account, optionally bounded by entry time."""
        stmt = select(Trade).where(Trade.account_id == str(account_id))
        if start is not None:
            stmt = stmt.where(Trade.entry_time >= start)
        if end is not None:
            stmt = stmt.where(Trade.entry_time < end)
        stmt = stmt.order_by(Trade.entry_time, Trade.trade_id)
        return list(self.session.scalars(stmt).unique())

    def realized(
        self, account_id: UUID
    ) -> tuple[Decimal, list[Trade]]:
        """Realized P&L and the trades it was computed from."""
        trades = self.trades_for(account_id)
        return realized_pnl_of(trades), trades

    def derived_figures(
        self, account: Account
    ) -> tuple[Decimal | None, Decimal | None, Decimal]:
        """Return ``(balance, equity, realized_pnl)`` for an account."""
        trades = self.trades_for(UUID(str(account.account_id)))
        realized = realized_pnl_of(trades)

        if account.initial_balance is None:
            balance = None
            equity = None
        else:
            balance = account.initial_balance + realized
            equity = balance

        return balance, equity, realized

    def to_read(self, account: Account) -> AccountRead:
        """Account row plus its derived figures."""
        balance, equity, realized = self.derived_figures(account)
        return to_account_read(
            account, balance=balance, equity=equity, realized_pnl=realized
        )

    # --- CRUD -----------------------------------------------------------

    def create(self, payload: AccountCreate) -> AccountRead:
        """Create an account."""
        account = Account(
            account_id=str(uuid4()),
            name=payload.name,
            broker=payload.broker_or_prop_firm,
            platform=payload.platform,
            currency=payload.currency,
            account_type=payload.account_type,
            status=payload.status,
            evaluation_stage=payload.evaluation_stage,
            initial_balance=payload.initial_balance,
            initial_equity=payload.initial_equity,
            daily_drawdown_limit=payload.daily_drawdown_limit,
            maximum_drawdown_limit=payload.maximum_drawdown_limit,
            profit_target=payload.profit_target,
            start_date=payload.start_date,
            notes=payload.notes,
        )
        self.session.add(account)
        self.session.flush()
        return self.to_read(account)

    def list(self) -> list[AccountRead]:
        """Every account, oldest first."""
        stmt = select(Account).order_by(Account.created_at, Account.account_id)
        return [self.to_read(account) for account in self.session.scalars(stmt)]

    def get(self, account_id: UUID) -> AccountRead:
        """One account with derived figures."""
        return self.to_read(self.get_model(account_id))

    def update(self, account_id: UUID, payload: AccountUpdate) -> AccountRead:
        """Apply a partial configuration update."""
        account = self.get_model(account_id)

        field_map = {
            "name": "name",
            "broker_or_prop_firm": "broker",
            "platform": "platform",
            "currency": "currency",
            "account_type": "account_type",
            "status": "status",
            "evaluation_stage": "evaluation_stage",
            "initial_balance": "initial_balance",
            "initial_equity": "initial_equity",
            "daily_drawdown_limit": "daily_drawdown_limit",
            "maximum_drawdown_limit": "maximum_drawdown_limit",
            "profit_target": "profit_target",
            "start_date": "start_date",
            "notes": "notes",
        }

        for schema_field, column in field_map.items():
            if schema_field not in payload.model_fields_set:
                continue
            setattr(account, column, getattr(payload, schema_field))

        self.session.flush()
        return self.to_read(account)

    # --- statistics -----------------------------------------------------

    def stats(
        self,
        account_id: UUID,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> AccountStatsRead:
        """Aggregate statistics for one account."""
        account = self.get_model(account_id)
        trades = self.trades_for(account_id, start, end)
        rows = [to_trade_row(trade) for trade in trades]

        eligible = [row for row in rows if row.net_pnl is not None]
        summary = summarize(total=len(rows), closed=len(rows), rows=eligible)

        balance, equity, _ = self.derived_figures(account)
        curve = build_equity_curve(rows, account.initial_balance)
        drawdown = max_drawdown(curve, account.initial_balance)

        exit_times = [
            trade.exit_time for trade in trades if trade.exit_time is not None
        ]
        entry_times = [trade.entry_time for trade in trades]

        return AccountStatsRead(
            account_id=account_id,
            total_trades=len(trades),
            closed_trades=sum(1 for trade in trades if trade.is_closed),
            open_trades=sum(
                1 for trade in trades if trade.status == "open"
            ),
            planned_trades=sum(
                1 for trade in trades if trade.status == "planned"
            ),
            cancelled_trades=sum(
                1 for trade in trades if trade.status == "cancelled"
            ),
            trades_with_pnl=summary.eligible,
            winning_trades=summary.winning,
            losing_trades=summary.losing,
            breakeven_trades=summary.breakeven,
            win_rate=summary.win_rate,
            gross_profit=summary.gross_profit,
            gross_loss=summary.gross_loss,
            net_pnl=summary.net_pnl,
            profit_factor=summary.profit_factor,
            expectancy=summary.expectancy,
            total_commission=summary.total_commission,
            total_swap=summary.total_swap,
            total_other_fees=summary.total_other_fees,
            largest_win=summary.largest_win,
            largest_loss=summary.largest_loss,
            max_drawdown=drawdown.max_drawdown,
            max_drawdown_percentage=drawdown.max_drawdown_percentage,
            balance=balance,
            equity=equity,
            first_trade_at=min(entry_times) if entry_times else None,
            last_trade_at=max(exit_times + entry_times)
            if (exit_times or entry_times)
            else None,
        )

    # --- equity history -------------------------------------------------

    def equity_curve(
        self,
        account_id: UUID,
        start: datetime | None = None,
        end: datetime | None = None,
        source: str = "realized",
    ) -> EquityCurveRead:
        """Equity history from recorded snapshots or realized results."""
        account = self.get_model(account_id)

        if source == "snapshots":
            return self._snapshot_curve(account, start, end)

        trades = self.trades_for(account_id, start, end)
        rows = [to_trade_row(trade) for trade in trades]
        starting = account.initial_balance if account.initial_balance is not None else ZERO
        curve = build_equity_curve(rows, starting)

        return EquityCurveRead(
            account_id=account_id,
            source="realized",
            starting_balance=starting,
            points=[
                EquityCurvePoint(
                    timestamp=point.timestamp,
                    balance=point.equity,
                    equity=point.equity,
                    cumulative_pnl=point.cumulative_pnl,
                    trade_id=point.trade_id,
                )
                for point in curve
            ],
        )

    def _snapshot_curve(
        self,
        account: Account,
        start: datetime | None,
        end: datetime | None,
    ) -> EquityCurveRead:
        """Equity history built from explicitly recorded snapshots."""
        stmt = select(AccountSnapshot).where(
            AccountSnapshot.account_id == account.account_id
        )
        if start is not None:
            stmt = stmt.where(AccountSnapshot.snapshot_time >= start)
        if end is not None:
            stmt = stmt.where(AccountSnapshot.snapshot_time < end)
        stmt = stmt.order_by(AccountSnapshot.snapshot_time, AccountSnapshot.snapshot_id)

        snapshots = list(self.session.scalars(stmt))

        return EquityCurveRead(
            account_id=UUID(str(account.account_id)),
            source="snapshots",
            starting_balance=account.initial_balance or ZERO,
            points=[
                EquityCurvePoint(
                    timestamp=snapshot.snapshot_time,  # type: ignore[arg-type]
                    balance=snapshot.balance,
                    equity=snapshot.equity,
                    cumulative_pnl=snapshot.realized_pnl,
                    trade_id=None,
                )
                for snapshot in snapshots
            ],
        )

    def add_snapshot(
        self, account_id: UUID, payload: BalanceSnapshotCreate
    ) -> BalanceSnapshotRead:
        """Record an observed balance/equity point."""
        self.get_model(account_id)

        if payload.balance is None and payload.equity is None:
            raise ValidationError(
                "Provide balance and/or equity for the snapshot."
            )

        snapshot = AccountSnapshot(
            snapshot_id=str(uuid4()),
            account_id=str(account_id),
            snapshot_time=ensure_utc(payload.snapshot_time),
            balance=payload.balance,
            equity=payload.equity if payload.equity is not None else payload.balance,
            realized_pnl=payload.realized_pnl,
            source=payload.source,
            note=payload.note,
        )
        self.session.add(snapshot)
        try:
            self.session.flush()
        except Exception as exc:  # pragma: no cover - driver specific
            self.session.rollback()
            raise ValidationError(
                "A snapshot already exists for this account at that time."
            ) from exc

        return to_snapshot_read(snapshot)

    def list_snapshots(self, account_id: UUID) -> list[BalanceSnapshotRead]:
        """All recorded snapshots for an account, oldest first."""
        self.get_model(account_id)
        stmt = (
            select(AccountSnapshot)
            .where(AccountSnapshot.account_id == str(account_id))
            .order_by(AccountSnapshot.snapshot_time, AccountSnapshot.snapshot_id)
        )
        return [to_snapshot_read(row) for row in self.session.scalars(stmt)]
