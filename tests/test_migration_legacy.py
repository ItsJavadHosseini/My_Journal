"""Migration tests.

Two guarantees are verified:

1. A database created by the original desktop application is upgraded in
   place, with every account and trade preserved and new columns
   backfilled.
2. The upgraded database still works with the desktop repository layer
   (raw SQL writes) and with the ORM used by the API.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from tests.conftest import PROJECT_ROOT


def _run_alembic(database_path: Path, revision: str = "head") -> None:
    """Migrate the given database file explicitly (no environment needed)."""
    from alembic import command
    from alembic.config import Config

    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    config.attributes["sqlalchemy_url"] = (
        f"sqlite:///{database_path.as_posix()}"
    )
    if revision == "head":
        command.upgrade(config, revision)
    else:
        command.downgrade(config, revision)


def _build_legacy_database(path: Path) -> UUID:
    """Create a database exactly as the *original* desktop application
    did, before this project introduced the API schema.

    The DDL below is a verbatim copy of the statements the desktop
    application used to run, which is what makes this a realistic legacy
    fixture.
    """
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE accounts (
                account_id TEXT PRIMARY KEY,
                name TEXT NOT NULL CHECK (length(trim(name)) > 0),
                broker TEXT,
                platform TEXT,
                currency TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE trades (
                trade_id TEXT PRIMARY KEY,
                account_id TEXT NOT NULL,
                position_id TEXT,
                symbol TEXT NOT NULL CHECK (length(trim(symbol)) > 0),
                direction TEXT NOT NULL
                    CHECK (direction IN ('BUY', 'SELL')),
                volume TEXT NOT NULL,
                entry_time TEXT NOT NULL,
                entry_price TEXT NOT NULL,
                stop_loss TEXT,
                take_profit TEXT,
                exit_time TEXT,
                exit_price TEXT,
                commission TEXT,
                swap TEXT,
                reported_profit TEXT,
                source_data TEXT NOT NULL DEFAULT '{}',
                FOREIGN KEY (account_id)
                    REFERENCES accounts(account_id)
                    ON DELETE CASCADE,
                CHECK (
                    (exit_time IS NULL AND exit_price IS NULL)
                    OR
                    (exit_time IS NOT NULL AND exit_price IS NOT NULL)
                )
            );

            CREATE INDEX idx_trades_account ON trades(account_id);
            CREATE INDEX idx_trades_account_entry_time
                ON trades(account_id, entry_time);
            CREATE INDEX idx_trades_account_symbol
                ON trades(account_id, symbol);
            CREATE INDEX idx_trades_account_position
                ON trades(account_id, position_id);
            """
        )

        account_id = "11111111-1111-4111-8111-111111111111"
        connection.execute(
            "INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?)",
            (
                account_id,
                "legacy prop account",
                "legacy broker",
                "mt5",
                "usd",
                "2026-01-02T09:00:00+00:00",
            ),
        )
        connection.execute(
            """
            INSERT INTO trades (
                trade_id, account_id, position_id, symbol, direction,
                volume, entry_time, entry_price, stop_loss, take_profit,
                exit_time, exit_price, commission, swap, reported_profit,
                source_data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "22222222-2222-4222-8222-222222222222",
                account_id,
                "555001",
                "GBPUSD",
                "SELL",
                "0.20",
                "2026-03-01T08:00:00+00:00",
                "1.2500",
                "1.2550",
                "1.2400",
                "2026-03-01T09:00:00+00:00",
                "1.2450",
                "-1.50",
                "-0.25",
                "100.00",
                "{}",
            ),
        )
        connection.execute(
            """
            INSERT INTO trades (
                trade_id, account_id, position_id, symbol, direction,
                volume, entry_time, entry_price, stop_loss, take_profit,
                exit_time, exit_price, commission, swap, reported_profit,
                source_data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "33333333-3333-4333-8333-333333333333",
                account_id,
                None,
                "EURUSD",
                "BUY",
                "0.10",
                "2026-03-02T10:00:00+00:00",
                "1.1000",
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                "{}",
            ),
        )
        connection.commit()
    finally:
        connection.close()

    return UUID(account_id)


def _account_id(path: Path) -> UUID:
    connection = sqlite3.connect(path)
    try:
        return UUID(
            connection.execute("SELECT account_id FROM accounts").fetchone()[0]
        )
    finally:
        connection.close()


def test_legacy_database_is_upgraded_in_place(tmp_path: Path) -> None:
    legacy_path = tmp_path / "legacy_journal.db"
    _build_legacy_database(legacy_path)

    _run_alembic(legacy_path)

    connection = sqlite3.connect(legacy_path)
    connection.row_factory = sqlite3.Row
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {"accounts", "trades"} <= tables
        assert {
            "trading_plans",
            "journal_entries",
            "tags",
            "trade_tags",
            "account_snapshots",
            "alembic_version",
        } <= tables

        accounts = connection.execute("SELECT * FROM accounts").fetchall()
        trades = connection.execute("SELECT * FROM trades").fetchall()
        assert len(accounts) == 1
        assert len(trades) == 2

        # Original data survives untouched.
        assert accounts[0]["name"] == "legacy prop account"
        assert accounts[0]["broker"] == "legacy broker"
        assert accounts[0]["currency"] == "usd"

        by_symbol = {row["symbol"]: row for row in trades}
        closed = by_symbol["GBPUSD"]
        assert closed["position_id"] == "555001"
        assert closed["volume"] == "0.20"
        assert closed["reported_profit"] == "100.00"

        # New columns are backfilled with documented semantics:
        # status from the exit fields, gross = reported profit,
        # net = reported profit + commission + swap.
        assert closed["status"] == "closed"
        assert closed["gross_pnl"] == "100.00"
        assert closed["net_pnl"] == "98.25"
        assert by_symbol["EURUSD"]["status"] == "open"
        assert by_symbol["EURUSD"]["net_pnl"] is None
        assert closed["created_at"] is not None

        version = connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()
        assert version[0] == "0001_initial"
    finally:
        connection.close()

    # The desktop layer can still write after the upgrade.
    from trading_journal.domain.models import (
        Trade as LegacyTrade,
        TradeDirection,
    )
    from trading_journal.models import Account as OrmAccount
    from trading_journal.storage.database import Database
    from trading_journal.storage.repositories import TradeRepository
    from sqlalchemy import select

    database = Database(legacy_path)
    account_id = _account_id(legacy_path)

    TradeRepository(database).save(
        LegacyTrade(
            account_id=account_id,
            symbol="USDJPY",
            direction=TradeDirection.BUY,
            volume=Decimal("0.30"),
            entry_time=datetime(2026, 3, 3, 12, 0, tzinfo=timezone.utc),
            entry_price=Decimal("150.00"),
        )
    )

    # ...and the API layer can read everything through the ORM.
    from trading_journal.db.session import build_engine, get_session_factory
    from trading_journal.db import session as session_module

    engine = build_engine(f"sqlite:///{legacy_path.as_posix()}")
    factory = get_session_factory().__class__(bind=engine, expire_on_commit=False)
    with factory() as session:
        rows = list(session.scalars(select(OrmAccount)))
        assert len(rows) == 1
        assert rows[0].name == "legacy prop account"
        assert rows[0].initial_balance is None
    engine.dispose()

    connection = sqlite3.connect(legacy_path)
    try:
        count = connection.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
        assert count == 3
        row = connection.execute(
            "SELECT status, created_at FROM trades WHERE symbol = 'USDJPY'"
        ).fetchone()
        assert row[0] == "open"
        assert row[1] is not None
    finally:
        connection.close()


def test_fresh_database_can_be_downgraded(tmp_path: Path) -> None:
    """Downgrading a fresh database removes the API schema cleanly."""
    database = tmp_path / "downgrade.db"

    _run_alembic(database)
    _run_alembic(database, revision="base")

    connection = sqlite3.connect(database)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert "trading_plans" not in tables
        assert "journal_entries" not in tables
        # The base tables remain, only their API columns are removed.
        assert {"accounts", "trades"} <= tables

        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(trades)")
        }
        assert "status" not in columns
        assert "net_pnl" not in columns
        assert "symbol" in columns
    finally:
        connection.close()
