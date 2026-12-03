"""Pre-trade risk check tests."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest

from tests.conftest import API_PREFIX, create_trade


def _plan(client: Any, **overrides: Any) -> dict[str, Any]:
    payload = {
        "name": "London breakout",
        "description": "Only high-volume London opens",
        "markets": ["forex"],
        "allowed_sessions": ["london"],
        "risk_per_trade_limit": "1",
        "daily_loss_limit": "2",
        "max_simultaneous_positions": 1,
        "is_active": True,
    }
    payload.update(overrides)
    response = client.post(f"{API_PREFIX}/trading-plans", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _check(client: Any, payload: dict[str, Any]) -> Any:
    response = client.post(f"{API_PREFIX}/risk/check", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _proposal(account_id: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "account_id": account_id,
        "symbol": "EURUSD",
        "direction": "BUY",
        "position_size": "0.1",
        "entry_price": "1.1000",
        "stop_loss": "1.0900",
        "take_profit": "1.1200",
        "contract_size": "100000",
        "same_quote_currency": True,
    }
    payload.update(overrides)
    return payload


def test_computable_risk_passes_clean_proposal(
    client: Any, account: dict[str, Any]
) -> None:
    result = _check(client, _proposal(account["account_id"]))

    assert result["passed"] is True
    assert result["violations"] == []
    # |1.10 - 1.09| * 0.1 * 100000 = 100
    assert result["risk_amount"] == "100"
    # 100 / 100000 * 100
    assert result["risk_percentage"] == "0.1"
    assert result["reward_risk_ratio"] == "2"
    assert result["reference_balance"] == "100000"
    assert result["account_status"] == "active"
    assert result["open_positions"] == 0
    assert result["warnings"] == []


def test_missing_instrument_metadata_only_warns(
    client: Any, account: dict[str, Any]
) -> None:
    payload = _proposal(account["account_id"])
    del payload["contract_size"]
    del payload["same_quote_currency"]

    result = _check(client, payload)

    # Nothing is invented: the risk amount stays unknown.
    assert result["risk_amount"] is None
    assert result["risk_percentage"] is None
    codes = {issue["code"] for issue in result["warnings"]}
    assert "MISSING_CONTRACT_SIZE" in codes
    assert result["passed"] is True


def test_missing_stop_loss_warns(
    client: Any, account: dict[str, Any]
) -> None:
    payload = _proposal(account["account_id"])
    del payload["stop_loss"]
    del payload["take_profit"]

    result = _check(client, payload)
    codes = {issue["code"] for issue in result["warnings"]}
    assert "MISSING_STOP_LOSS" in codes
    assert "MISSING_TAKE_PROFIT" in codes
    assert result["reward_risk_ratio"] is None


def test_explicit_risk_amount_is_used_when_not_computable(
    client: Any, account: dict[str, Any]
) -> None:
    payload = _proposal(account["account_id"])
    del payload["contract_size"]
    payload["risk_amount"] = "250"

    result = _check(client, payload)
    assert result["risk_amount"] == "250"
    assert result["risk_percentage"] == "0.25"


def test_risk_per_trade_limit_is_a_hard_violation(
    client: Any, account: dict[str, Any]
) -> None:
    plan = _plan(client)
    # 0.01 * 2.0 * 100000 = 2000 => 2% of the 100000 balance > 1% limit
    result = _check(
        client,
        _proposal(
            account["account_id"],
            plan_id=plan["plan_id"],
            position_size="2",
        ),
    )

    assert result["passed"] is False
    codes = {issue["code"] for issue in result["violations"]}
    assert codes == {"RISK_PER_TRADE_LIMIT"}
    issue = result["violations"][0]
    assert issue["limit"] == "1"
    assert issue["actual"] == "2"


def test_max_simultaneous_positions_is_enforced(
    client: Any, account: dict[str, Any]
) -> None:
    plan = _plan(client, max_simultaneous_positions=1)
    account_id = account["account_id"]
    create_trade(
        client,
        account_id,
        status="open",
        exit_time=None,
        exit_price=None,
        gross_pnl=None,
        initial_risk_amount="100",
    )

    result = _check(client, _proposal(account_id, plan_id=plan["plan_id"]))

    assert result["passed"] is False
    codes = {issue["code"] for issue in result["violations"]}
    assert "MAX_SIMULTANEOUS_POSITIONS" in codes
    assert result["open_positions"] == 1
    # existing open risk 100 + proposed 100
    assert result["aggregate_open_risk"] == "200"


def test_incomplete_open_risk_produces_a_warning(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    create_trade(
        client,
        account_id,
        status="open",
        exit_time=None,
        exit_price=None,
        gross_pnl=None,
        initial_risk_amount=None,
    )

    result = _check(client, _proposal(account_id))
    codes = {issue["code"] for issue in result["warnings"]}
    assert "INCOMPLETE_OPEN_RISK" in codes


def test_daily_drawdown_limit_is_enforced(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    create_trade(
        client,
        account_id,
        gross_pnl="-6000",
        commission="0",
        swap="0",
        entry_time=now,
        exit_time=now,
    )

    result = _check(client, _proposal(account_id))

    # 5% of 100000 = 5000, today's realized loss is 6000.
    assert result["passed"] is False
    issue = next(
        item
        for item in result["violations"]
        if item["code"] == "DAILY_DRAWDOWN_LIMIT"
    )
    assert issue["limit"] == "5000"
    assert issue["actual"] == "6000"
    assert result["daily_realized_loss"] == "-6000"


def test_maximum_drawdown_limit_is_enforced(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    # A 12% decline exceeds the configured 10% maximum drawdown.
    create_trade(
        client,
        account_id,
        gross_pnl="-12000",
        commission="0",
        swap="0",
        initial_risk_amount=None,
    )

    result = _check(client, _proposal(account_id))
    codes = {item["code"] for item in result["violations"]}
    assert "MAXIMUM_DRAWDOWN_LIMIT" in codes
    assert result["current_drawdown"] == "12000"


def test_breached_account_is_a_hard_violation(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    client.patch(
        f"{API_PREFIX}/accounts/{account_id}", json={"status": "breached"}
    )

    result = _check(client, _proposal(account_id))
    assert result["passed"] is False
    assert {item["code"] for item in result["violations"]} == {
        "ACCOUNT_BREACHED"
    }


def test_paused_account_only_warns(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    client.patch(
        f"{API_PREFIX}/accounts/{account_id}", json={"status": "paused"}
    )

    result = _check(client, _proposal(account_id))
    assert result["passed"] is True
    assert {item["code"] for item in result["warnings"]} == {"ACCOUNT_PAUSED"}


def test_inactive_plan_warns(
    client: Any, account: dict[str, Any]
) -> None:
    plan = _plan(client, is_active=False)
    result = _check(
        client,
        _proposal(account["account_id"], plan_id=plan["plan_id"]),
    )
    assert {item["code"] for item in result["warnings"]} == {"PLAN_INACTIVE"}


def test_unknown_account_and_plan(client: Any, account: dict[str, Any]) -> None:
    missing_account = client.post(
        f"{API_PREFIX}/risk/check",
        json=_proposal("00000000-0000-0000-0000-000000000000"),
    )
    assert missing_account.status_code == 404

    missing_plan = client.post(
        f"{API_PREFIX}/risk/check",
        json=_proposal(
            account["account_id"],
            plan_id="00000000-0000-0000-0000-000000000000",
        ),
    )
    assert missing_plan.status_code == 404


def test_invalid_proposal_is_rejected(
    client: Any, account: dict[str, Any]
) -> None:
    payload = _proposal(account["account_id"], position_size="0")
    response = client.post(f"{API_PREFIX}/risk/check", json=payload)
    assert response.status_code == 422
