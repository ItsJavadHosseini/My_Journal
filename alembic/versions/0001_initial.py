"""Initial API schema.

This revision serves two cases:

* a brand new database, which receives the complete schema;
* a database created by the original desktop application, which already
  contains ``accounts`` and ``trades`` with user data. Only the missing
  columns are added (SQLite ``ALTER TABLE``) and existing rows are
  backfilled, so no historical trade is ever dropped or rewritten.

Revision ID: 0001_initial
Revises:
Create Date: 2026-10-26

"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from alembic import op

from trading_journal.db.types import Money, UTCDateTime

# revision identifiers, used by Alembic.
revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | list[str] | None = None
depends_on: str | list[str] | None = None

#: Columns that exist in the original desktop schema (informational).
LEGACY_ACCOUNT_COLUMNS = (
    "account_id",
    "name",
    "broker",
    "platform",
    "currency",
    "created_at",
)
LEGACY_TRADE_COLUMNS = (
    "trade_id",
    "account_id",
    "position_id",
    "symbol",
    "direction",
    "volume",
    "entry_time",
    "entry_price",
    "stop_loss",
    "take_profit",
    "exit_time",
    "exit_price",
    "commission",
    "swap",
    "reported_profit",
    "source_data",
)


def _account_columns() -> dict[str, sa.Column[Any]]:
    """Full ``accounts`` schema (fresh databases)."""
    return {
        "account_id": sa.Column("account_id", sa.String(36), primary_key=True),
        "name": sa.Column("name", sa.String(120), nullable=False),
        "broker": sa.Column("broker", sa.String(120), nullable=True),
        "platform": sa.Column("platform", sa.String(120), nullable=True),
        "currency": sa.Column("currency", sa.String(8), nullable=True),
        "account_type": sa.Column(
            "account_type",
            sa.String(20),
            nullable=False,
            server_default="personal",
        ),
        "status": sa.Column(
            "status", sa.String(20), nullable=False, server_default="active"
        ),
        "evaluation_stage": sa.Column(
            "evaluation_stage", sa.String(40), nullable=True
        ),
        "initial_balance": sa.Column("initial_balance", Money(), nullable=True),
        "initial_equity": sa.Column("initial_equity", Money(), nullable=True),
        "daily_drawdown_limit": sa.Column(
            "daily_drawdown_limit", Money(), nullable=True
        ),
        "maximum_drawdown_limit": sa.Column(
            "maximum_drawdown_limit", Money(), nullable=True
        ),
        "profit_target": sa.Column("profit_target", Money(), nullable=True),
        "start_date": sa.Column("start_date", sa.Date(), nullable=True),
        "notes": sa.Column("notes", sa.Text(), nullable=True),
        "created_at": sa.Column(
            "created_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        "updated_at": sa.Column(
            "updated_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    }


def _trade_columns() -> dict[str, sa.Column[Any]]:
    """Full ``trades`` schema (fresh databases)."""
    return {
        "trade_id": sa.Column("trade_id", sa.String(36), primary_key=True),
        "account_id": sa.Column(
            "account_id",
            sa.String(36),
            sa.ForeignKey("accounts.account_id", ondelete="CASCADE"),
            nullable=False,
        ),
        "position_id": sa.Column("position_id", sa.String(64), nullable=True),
        "symbol": sa.Column("symbol", sa.String(32), nullable=False),
        "market": sa.Column("market", sa.String(32), nullable=True),
        "direction": sa.Column("direction", sa.String(8), nullable=False),
        "setup_name": sa.Column("setup_name", sa.String(120), nullable=True),
        "strategy_name": sa.Column(
            "strategy_name", sa.String(120), nullable=True
        ),
        "timeframe": sa.Column("timeframe", sa.String(16), nullable=True),
        "session": sa.Column("session", sa.String(32), nullable=True),
        "plan_id": sa.Column(
            "plan_id",
            sa.String(36),
            sa.ForeignKey("trading_plans.plan_id", ondelete="SET NULL"),
            nullable=True,
        ),
        "volume": sa.Column("volume", Money(), nullable=False),
        "contract_size": sa.Column("contract_size", Money(), nullable=True),
        "entry_time": sa.Column("entry_time", UTCDateTime(), nullable=False),
        "entry_price": sa.Column("entry_price", Money(), nullable=False),
        "stop_loss": sa.Column("stop_loss", Money(), nullable=True),
        "take_profit": sa.Column("take_profit", Money(), nullable=True),
        "exit_time": sa.Column("exit_time", UTCDateTime(), nullable=True),
        "exit_price": sa.Column("exit_price", Money(), nullable=True),
        "status": sa.Column(
            "status", sa.String(16), nullable=False, server_default="open"
        ),
        "reported_profit": sa.Column(
            "reported_profit", Money(), nullable=True
        ),
        "gross_pnl": sa.Column("gross_pnl", Money(), nullable=True),
        "commission": sa.Column("commission", Money(), nullable=True),
        "swap": sa.Column("swap", Money(), nullable=True),
        "other_fees": sa.Column("other_fees", Money(), nullable=True),
        "net_pnl": sa.Column("net_pnl", Money(), nullable=True),
        "initial_risk_amount": sa.Column(
            "initial_risk_amount", Money(), nullable=True
        ),
        "realized_r_multiple": sa.Column(
            "realized_r_multiple", Money(), nullable=True
        ),
        "risk_percentage": sa.Column("risk_percentage", Money(), nullable=True),
        "planned_reward_risk_ratio": sa.Column(
            "planned_reward_risk_ratio", Money(), nullable=True
        ),
        "execution_notes": sa.Column("execution_notes", sa.Text(), nullable=True),
        "source_data": sa.Column(
            "source_data",
            sa.Text(),
            nullable=False,
            server_default="{}",
        ),
        "created_at": sa.Column(
            "created_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        "updated_at": sa.Column(
            "updated_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    }


def _add_missing_columns(
    inspector: sa.Inspector,
    table: str,
    desired: dict[str, sa.Column[Any]],
) -> set[str]:
    """Add columns that the table does not have yet; return their names.

    SQLite rejects ``ALTER TABLE ... ADD COLUMN ... DEFAULT CURRENT_TIMESTAMP``,
    so function defaults are dropped and the column is added as nullable.
    The API layer always writes these values explicitly, and existing rows
    are populated by the backfill that follows.
    """
    existing = {column["name"] for column in inspector.get_columns(table)}
    added: set[str] = set()

    for name, column in desired.items():
        if name in existing:
            continue

        server_default = getattr(
            column, "server_default", None
        )
        default_arg = getattr(server_default, "arg", server_default)
        function_default = isinstance(default_arg, sa.TextClause)

        new_column = sa.Column(
            column.name,
            column.type,
            nullable=column.nullable if not function_default else True,
            server_default=(
                None if function_default else column.server_default
            ),
            autoincrement=False,
        )
        op.add_column(table, new_column)
        added.add(name)

    return added


def _backfill_trades(connection: sa.Connection, added: set[str]) -> None:
    """Populate new columns for rows written by the desktop application."""
    if "status" in added:
        connection.execute(
            sa.text(
                "UPDATE trades SET status = CASE "
                "WHEN exit_time IS NOT NULL AND exit_price IS NOT NULL "
                "THEN 'closed' ELSE 'open' END"
            )
        )

    if "gross_pnl" in added:
        connection.execute(
            sa.text(
                "UPDATE trades SET gross_pnl = reported_profit "
                "WHERE gross_pnl IS NULL AND reported_profit IS NOT NULL"
            )
        )

    if "net_pnl" in added:
        # Documented convention for imported broker reports: the reported
        # profit excludes commission and swap, so net = profit + costs.
        # Decimal arithmetic keeps the result exact.
        rows = connection.execute(
            sa.text(
                "SELECT trade_id, reported_profit, commission, swap, other_fees "
                "FROM trades "
                "WHERE net_pnl IS NULL AND reported_profit IS NOT NULL"
            )
        ).fetchall()

        for row in rows:
            costs = sum(
                (
                    Decimal(str(value))
                    for value in (row[2], row[3], row[4])
                    if value is not None
                ),
                Decimal("0"),
            )
            net = Decimal(str(row[1])) + costs
            connection.execute(
                sa.text(
                    "UPDATE trades SET net_pnl = :value WHERE trade_id = :trade_id"
                ),
                {"value": format(net, "f"), "trade_id": row[0]},
            )

    if "created_at" in added:
        connection.execute(
            sa.text(
                "UPDATE trades SET created_at = entry_time "
                "WHERE created_at IS NULL OR created_at = ''"
            )
        )

    if "updated_at" in added:
        connection.execute(
            sa.text(
                "UPDATE trades SET updated_at = COALESCE(entry_time, created_at) "
                "WHERE updated_at IS NULL OR updated_at = ''"
            )
        )


def _backfill_accounts(connection: sa.Connection, added: set[str]) -> None:
    """Populate new account columns for existing rows."""
    if "updated_at" in added:
        connection.execute(
            sa.text(
                "UPDATE accounts SET updated_at = COALESCE(created_at, updated_at) "
                "WHERE updated_at IS NULL OR updated_at = ''"
            )
        )


def _create_new_tables() -> None:
    """Tables introduced by the API, created on both paths."""
    op.create_table(
        "trading_plans",
        sa.Column("plan_id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "markets", sa.JSON(), nullable=False, server_default="[]"
        ),
        sa.Column(
            "allowed_sessions", sa.JSON(), nullable=False, server_default="[]"
        ),
        sa.Column("setup_criteria", sa.Text(), nullable=True),
        sa.Column("entry_rules", sa.Text(), nullable=True),
        sa.Column("exit_rules", sa.Text(), nullable=True),
        sa.Column("stop_loss_rules", sa.Text(), nullable=True),
        sa.Column("position_sizing_rules", sa.Text(), nullable=True),
        sa.Column("risk_per_trade_limit", Money(), nullable=True),
        sa.Column("daily_loss_limit", Money(), nullable=True),
        sa.Column("max_simultaneous_positions", sa.Integer(), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default="1"
        ),
        sa.Column(
            "created_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "max_simultaneous_positions IS NULL OR "
            "max_simultaneous_positions > 0",
            name="ck_trading_plans_positions_positive",
        ),
        sa.CheckConstraint(
            "risk_per_trade_limit IS NULL OR risk_per_trade_limit >= 0",
            name="ck_trading_plans_risk_limit_non_negative",
        ),
    )

    op.create_table(
        "journal_entries",
        sa.Column("entry_id", sa.String(36), primary_key=True),
        sa.Column(
            "trade_id",
            sa.String(36),
            sa.ForeignKey("trades.trade_id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("pre_trade_thesis", sa.Text(), nullable=True),
        sa.Column("market_context", sa.Text(), nullable=True),
        sa.Column("entry_rationale", sa.Text(), nullable=True),
        sa.Column("exit_rationale", sa.Text(), nullable=True),
        sa.Column("emotions_before", sa.Text(), nullable=True),
        sa.Column("emotions_during", sa.Text(), nullable=True),
        sa.Column("discipline_score", sa.Integer(), nullable=True),
        sa.Column(
            "rule_violations", sa.JSON(), nullable=False, server_default="[]"
        ),
        sa.Column("lessons_learned", sa.Text(), nullable=True),
        sa.Column("screenshot_reference", sa.String(512), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column(
            "created_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "discipline_score IS NULL OR "
            "(discipline_score >= 1 AND discipline_score <= 5)",
            name="ck_journal_entries_discipline_score_range",
        ),
    )

    op.create_table(
        "tags",
        sa.Column("tag_id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column(
            "created_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("name", "kind", name="uq_tags_name_kind"),
        sa.CheckConstraint(
            "kind IN ('setup', 'strategy', 'session', "
            "'market_condition', 'mistake', 'custom')",
            name="ck_tags_kind_allowed",
        ),
    )

    op.create_table(
        "trade_tags",
        sa.Column(
            "trade_id",
            sa.String(36),
            sa.ForeignKey("trades.trade_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "tag_id",
            sa.String(36),
            sa.ForeignKey("tags.tag_id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    op.create_table(
        "account_snapshots",
        sa.Column("snapshot_id", sa.String(36), primary_key=True),
        sa.Column(
            "account_id",
            sa.String(36),
            sa.ForeignKey("accounts.account_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("snapshot_time", UTCDateTime(), nullable=False),
        sa.Column("balance", Money(), nullable=True),
        sa.Column("equity", Money(), nullable=True),
        sa.Column("realized_pnl", Money(), nullable=True),
        sa.Column(
            "source", sa.String(20), nullable=False, server_default="manual"
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            UTCDateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )


# Indexes this revision adds to the legacy ``trades`` table. They have to
# disappear again on downgrade, before any column they cover is dropped.
API_TRADE_INDEXES = (
    "ix_trades_plan_id",
    "idx_trades_account_status",
    "idx_trades_account_strategy",
    "idx_trades_account_setup",
    "idx_trades_account_session",
    "idx_trades_account_market",
)

INDEX_STATEMENTS = (
    # Original desktop index names (no-ops when already present).
    "CREATE INDEX IF NOT EXISTS idx_trades_account ON trades (account_id)",
    "CREATE INDEX IF NOT EXISTS idx_trades_account_entry_time "
    "ON trades (account_id, entry_time)",
    "CREATE INDEX IF NOT EXISTS idx_trades_account_symbol "
    "ON trades (account_id, symbol)",
    "CREATE INDEX IF NOT EXISTS idx_trades_account_position "
    "ON trades (account_id, position_id)",
    # Indexes added by the API.
    "CREATE INDEX IF NOT EXISTS ix_trades_plan_id ON trades (plan_id)",
    "CREATE INDEX IF NOT EXISTS idx_trades_account_status "
    "ON trades (account_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_trades_account_strategy "
    "ON trades (account_id, strategy_name)",
    "CREATE INDEX IF NOT EXISTS idx_trades_account_setup "
    "ON trades (account_id, setup_name)",
    "CREATE INDEX IF NOT EXISTS idx_trades_account_session "
    "ON trades (account_id, session)",
    "CREATE INDEX IF NOT EXISTS idx_trades_account_market "
    "ON trades (account_id, market)",
    "CREATE INDEX IF NOT EXISTS ix_account_snapshots_account_id "
    "ON account_snapshots (account_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_account_snapshots_time "
    "ON account_snapshots (account_id, snapshot_time)",
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    account_columns = _account_columns()
    trade_columns = _trade_columns()

    if "accounts" in existing_tables:
        # Legacy database: extend it without touching existing rows.
        added_accounts = _add_missing_columns(
            inspector, "accounts", account_columns
        )
        if added_accounts:
            _backfill_accounts(bind, added_accounts)

        if "trades" in existing_tables:
            added_trades = _add_missing_columns(
                inspector, "trades", trade_columns
            )
            if added_trades:
                _backfill_trades(bind, added_trades)
        else:
            op.create_table("trades", *trade_columns.values())
    else:
        # Fresh database: create the complete schema up front.
        op.create_table("accounts", *account_columns.values())
        op.create_table("trades", *trade_columns.values())

    if "trading_plans" not in existing_tables:
        _create_new_tables()

    for statement in INDEX_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1) Drop the foreign key column that points at a table below, before
    #    that table disappears (reflecting a table with a dangling
    #    reference fails). Indexes over columns that disappear go first,
    #    otherwise the table rebuild would try to recreate them.
    if "trades" in existing_tables:
        trade_columns = {
            column["name"] for column in inspector.get_columns("trades")
        }
        existing_indexes = {
            index["name"] for index in inspector.get_indexes("trades")
        }
        for index_name in API_TRADE_INDEXES:
            if index_name in existing_indexes:
                op.drop_index(index_name, table_name="trades")

        if "plan_id" in trade_columns:
            with op.batch_alter_table("trades") as batch_op:
                batch_op.drop_column("plan_id")

    # 2) Drop the tables this revision introduced.
    for table in (
        "account_snapshots",
        "trade_tags",
        "tags",
        "journal_entries",
        "trading_plans",
    ):
        if table in existing_tables:
            op.drop_table(table)

    if "accounts" not in existing_tables:
        return

    # 3) Drop the columns this revision added to the legacy tables.
    desired_accounts = set(_account_columns())
    desired_trades = set(_trade_columns()) - {"plan_id"}

    for name in sorted(desired_accounts - set(LEGACY_ACCOUNT_COLUMNS)):
        if name in {
            column["name"] for column in inspector.get_columns("accounts")
        }:
            with op.batch_alter_table("accounts") as batch_op:
                batch_op.drop_column(name)

    if "trades" in existing_tables:
        for name in sorted(desired_trades - set(LEGACY_TRADE_COLUMNS)):
            if name in {
                column["name"] for column in inspector.get_columns("trades")
            }:
                with op.batch_alter_table("trades") as batch_op:
                    batch_op.drop_column(name)
