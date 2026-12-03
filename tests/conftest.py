"""Shared pytest fixtures.

The suite runs against an isolated SQLite file in the project's ``data``
directory, migrated with the project's real Alembic migration. The
user's journal database (``data/trading_journal.db``) is never opened by
the tests.

``DATABASE_URL`` is set at import time - before any test module imports
the application - so no module can cache a path pointing at the real
journal.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
API_PREFIX = "/api/v1"

#: Unique per interpreter so parallel or repeated runs never collide.
TEST_DB_PATH = PROJECT_ROOT / "data" / f"test_session_{os.getpid()}.db"

for _suffix in ("", "-wal", "-shm"):
    (TEST_DB_PATH.parent / (TEST_DB_PATH.name + _suffix)).unlink(
        missing_ok=True
    )

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

# Make sure no cached settings or engine point at the real journal.
from trading_journal.core.config import get_settings  # noqa: E402
from trading_journal.db.session import reset_engine  # noqa: E402

get_settings.cache_clear()
reset_engine()


@pytest.fixture(scope="session", autouse=True)
def _remove_test_database() -> Iterator[None]:
    """Delete the temporary database when the suite finishes."""
    yield
    reset_engine()
    for suffix in ("", "-wal", "-shm"):
        (TEST_DB_PATH.parent / (TEST_DB_PATH.name + suffix)).unlink(
            missing_ok=True
        )


@pytest.fixture(scope="session")
def app() -> Any:
    """Migrate the test database and build the application."""
    from alembic import command
    from alembic.config import Config

    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    command.upgrade(config, "head")

    from trading_journal.api.main import create_app

    return create_app()


@pytest.fixture(scope="session")
def client(app: Any) -> Iterator[Any]:
    """HTTP client bound to the migrated test application."""
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


# --- reusable payloads ---------------------------------------------------


@pytest.fixture()
def account_payload() -> dict[str, Any]:
    """A prop account with risk limits and a known starting balance."""
    return {
        "name": "Funded 100k",
        "broker_or_prop_firm": "FTMO",
        "platform": "mt5",
        "currency": "USD",
        "account_type": "prop",
        "initial_balance": "100000",
        "daily_drawdown_limit": "5",
        "maximum_drawdown_limit": "10",
        "profit_target": "10000",
        "start_date": "2026-01-01",
        "notes": "evaluation phase 1",
    }


@pytest.fixture()
def account(client: Any, account_payload: dict[str, Any]) -> dict[str, Any]:
    """A freshly created account, isolated per test."""
    response = client.post(f"{API_PREFIX}/accounts", json=account_payload)
    assert response.status_code == 201, response.text
    return response.json()


def make_trade_payload(account_id: str, **overrides: Any) -> dict[str, Any]:
    """A deterministic closed trade; override any field per test."""
    payload: dict[str, Any] = {
        "account_id": account_id,
        "symbol": "EURUSD",
        "direction": "BUY",
        "position_size": "1",
        "entry_time": "2026-01-05T10:00:00Z",
        "entry_price": "1.1000",
        "stop_loss": "1.0900",
        "take_profit": "1.1200",
        "status": "closed",
        "exit_time": "2026-01-05T12:00:00Z",
        "exit_price": "1.1200",
        "gross_pnl": "200",
        "commission": "-2",
        "swap": "-1",
        "initial_risk_amount": "100",
    }
    payload.update(overrides)
    return payload


def create_trade(client: Any, account_id: str, **overrides: Any) -> dict[str, Any]:
    """Create a trade through the API and return its JSON body."""
    response = client.post(
        f"{API_PREFIX}/trades",
        json=make_trade_payload(account_id, **overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()
