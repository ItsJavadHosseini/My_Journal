"""Trading account and balance snapshot models.

The ``accounts`` table is an extension of the schema created by the
original desktop application, so every column that the desktop layer does
not write must be nullable or carry a server-side default.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from trading_journal.db.base import Base
from trading_journal.db.types import Money, UTCDateTime
from trading_journal.models._helpers import utcnow

ACCOUNT_TYPES = ("personal", "demo", "prop")
ACCOUNT_STATUSES = ("active", "paused", "passed", "breached", "closed")


class Account(Base):
    """A trading account (personal, demo, or prop-firm evaluation)."""

    __tablename__ = "accounts"

    account_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)

    #: Broker or prop firm name (legacy column name is ``broker``).
    broker: Mapped[str | None] = mapped_column(String(120), nullable=True)
    platform: Mapped[str | None] = mapped_column(String(120), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True)

    account_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="personal", server_default="personal"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default="active"
    )

    #: Evaluation stage, deliberately separate from ``status`` so that a
    #: funded account can still be paused, breached, or closed.
    evaluation_stage: Mapped[str | None] = mapped_column(
        String(40), nullable=True
    )

    initial_balance: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    initial_equity: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )

    #: Risk limits configured on the account, expressed as percentages of
    #: the reference balance (see README "Balance and equity").
    daily_drawdown_limit: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    maximum_drawdown_limit: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )

    #: Profit target in the account currency (absolute amount).
    profit_target: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )

    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[object] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )
    updated_at: Mapped[object] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    trades: Mapped[list["Trade"]] = relationship(  # noqa: F821
        back_populates="account",
        lazy="selectin",
        passive_deletes=True,
    )
    snapshots: Mapped[list["AccountSnapshot"]] = relationship(
        back_populates="account",
        lazy="selectin",
        order_by="AccountSnapshot.snapshot_time",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<Account {self.account_id} {self.name!r}>"


class AccountSnapshot(Base):
    """Explicit balance/equity observation.

    Historical balances are only known when somebody records them; the API
    never pretends that a current balance describes the past.
    """

    __tablename__ = "account_snapshots"

    snapshot_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("accounts.account_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    snapshot_time: Mapped[object] = mapped_column(UTCDateTime(), nullable=False)
    balance: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)
    equity: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)
    realized_pnl: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="manual", server_default="manual"
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    account: Mapped[Account] = relationship(back_populates="snapshots")

    __table_args__ = (
        Index(
            "uq_account_snapshots_time",
            "account_id",
            "snapshot_time",
            unique=True,
        ),
    )

    def __repr__(self) -> str:
        return f"<AccountSnapshot {self.snapshot_id} {self.account_id}>"
