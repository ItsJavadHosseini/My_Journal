"""Trade, trading plan, journal entry, and tag models.

Scope note (documented simplification): one ``Trade`` row represents one
position. Partial exits, order fills, and multi-leg positions are future
work; the schema keeps ``position_id`` and optional cost/risk columns so
that they can be added without a rewrite.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from trading_journal.db.base import Base
from trading_journal.db.types import Money, UTCDateTime
from trading_journal.models._helpers import utcnow

TRADE_STATUSES = ("planned", "open", "closed", "cancelled")
TRADE_DIRECTIONS = ("BUY", "SELL")


class Trade(Base):
    """One position: entry, optional exit, costs, and derived metrics."""

    __tablename__ = "trades"

    trade_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("accounts.account_id", ondelete="CASCADE"),
        nullable=False,
    )

    #: Broker ticket / position identifier from the source platform.
    position_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    market: Mapped[str | None] = mapped_column(String(32), nullable=True)
    direction: Mapped[str] = mapped_column(String(8), nullable=False)

    setup_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    strategy_name: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    timeframe: Mapped[str | None] = mapped_column(String(16), nullable=True)
    session: Mapped[str | None] = mapped_column(String(32), nullable=True)

    plan_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("trading_plans.plan_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    #: Legacy column name for position size (lots/units).
    volume: Mapped[Decimal] = mapped_column(Money(), nullable=False)

    #: Optional instrument metadata snapshot used for risk/PnL math.
    contract_size: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )

    entry_time: Mapped[object] = mapped_column(UTCDateTime(), nullable=False)
    entry_price: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    stop_loss: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)
    take_profit: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)

    exit_time: Mapped[object | None] = mapped_column(
        UTCDateTime(), nullable=True
    )
    exit_price: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="open", server_default="open"
    )

    # --- Profit and loss -------------------------------------------------
    #: Legacy column: profit reported by the source platform.
    reported_profit: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    gross_pnl: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)
    commission: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)
    swap: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)
    other_fees: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)
    net_pnl: Mapped[Decimal | None] = mapped_column(Money(), nullable=True)

    # --- Risk ------------------------------------------------------------
    initial_risk_amount: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    realized_r_multiple: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    risk_percentage: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    planned_reward_risk_ratio: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )

    execution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_data: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}", server_default="{}"
    )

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

    account: Mapped["Account"] = relationship(  # noqa: F821
        back_populates="trades",
        lazy="joined",
    )
    plan: Mapped["TradingPlan | None"] = relationship(  # noqa: F821
        back_populates="trades", lazy="joined"
    )
    journal_entry: Mapped["JournalEntry | None"] = relationship(  # noqa: F821
        back_populates="trade",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    tags: Mapped[list["Tag"]] = relationship(  # noqa: F821
        secondary="trade_tags",
        back_populates="trades",
        lazy="selectin",
    )

    __table_args__ = (
        # Index names kept identical to the original desktop schema so the
        # same names exist on legacy and freshly created databases.
        Index("idx_trades_account", "account_id"),
        Index("idx_trades_account_entry_time", "account_id", "entry_time"),
        Index("idx_trades_account_symbol", "account_id", "symbol"),
        Index("idx_trades_account_position", "account_id", "position_id"),
        Index("idx_trades_account_status", "account_id", "status"),
        Index("idx_trades_account_strategy", "account_id", "strategy_name"),
        Index("idx_trades_account_setup", "account_id", "setup_name"),
        Index("idx_trades_account_session", "account_id", "session"),
        Index("idx_trades_account_market", "account_id", "market"),
    )

    def __repr__(self) -> str:
        return f"<Trade {self.trade_id} {self.symbol} {self.status}>"

    @property
    def is_closed(self) -> bool:
        """A trade is closed when it carries both exit fields."""
        return self.exit_time is not None and self.exit_price is not None


class TradingPlan(Base):
    """Strategy / trading-plan definition referenced by trades."""

    __tablename__ = "trading_plans"

    plan_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    markets: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    allowed_sessions: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )

    setup_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    exit_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    stop_loss_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    position_sizing_rules: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    #: Percent of the reference balance risked on a single trade.
    risk_per_trade_limit: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    #: Percent of the reference balance lost per day before stopping.
    daily_loss_limit: Mapped[Decimal | None] = mapped_column(
        Money(), nullable=True
    )
    max_simultaneous_positions: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default="1"
    )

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

    trades: Mapped[list[Trade]] = relationship(back_populates="plan")

    __table_args__ = (
        CheckConstraint(
            "max_simultaneous_positions IS NULL OR "
            "max_simultaneous_positions > 0",
            name="positions_positive",
        ),
        CheckConstraint(
            "risk_per_trade_limit IS NULL OR risk_per_trade_limit >= 0",
            name="risk_limit_non_negative",
        ),
    )

    def __repr__(self) -> str:
        return f"<TradingPlan {self.plan_id} {self.name!r}>"


class JournalEntry(Base):
    """Qualitative notes attached to a single trade."""

    __tablename__ = "journal_entries"

    entry_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    trade_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trades.trade_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    pre_trade_thesis: Mapped[str | None] = mapped_column(Text, nullable=True)
    market_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    exit_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotions_before: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotions_during: Mapped[str | None] = mapped_column(Text, nullable=True)
    discipline_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rule_violations: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    lessons_learned: Mapped[str | None] = mapped_column(Text, nullable=True)
    screenshot_reference: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )
    tags: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )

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

    trade: Mapped[Trade] = relationship(back_populates="journal_entry")

    __table_args__ = (
        CheckConstraint(
            "discipline_score IS NULL OR "
            "(discipline_score >= 1 AND discipline_score <= 5)",
            name="discipline_score_range",
        ),
    )

    def __repr__(self) -> str:
        return f"<JournalEntry {self.entry_id} trade={self.trade_id}>"


#: Classification vocabulary. ``kind`` separates structured categories
#: (setup, strategy, session, market_condition, mistake) from free-form
#: user tags instead of stuffing everything into an unvalidated column.
TAG_KINDS = ("setup", "strategy", "session", "market_condition", "mistake", "custom")


class Tag(Base):
    """Normalized tag used to classify trades."""

    __tablename__ = "tags"

    tag_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="custom")
    created_at: Mapped[object] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    trades: Mapped[list[Trade]] = relationship(
        secondary="trade_tags", back_populates="tags"
    )

    __table_args__ = (
        UniqueConstraint("name", "kind", name="uq_tags_name_kind"),
        CheckConstraint(
            "kind IN ('setup', 'strategy', 'session', "
            "'market_condition', 'mistake', 'custom')",
            name="kind_allowed",
        ),
    )

    def __repr__(self) -> str:
        return f"<Tag {self.name} ({self.kind})>"


#: Association between trades and normalized tags.
trade_tags = Table(
    "trade_tags",
    Base.metadata,
    Column(
        "trade_id",
        String(36),
        ForeignKey("trades.trade_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tag_id",
        String(36),
        ForeignKey("tags.tag_id", ondelete="CASCADE"),
        primary_key=True,
    ),
)
