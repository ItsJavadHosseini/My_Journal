"""Trading plan, journal entry, and tag tests."""

from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import API_PREFIX, create_trade

# --- trading plans --------------------------------------------------------


def test_plan_crud(client: Any) -> None:
    payload = {
        "name": "London breakout",
        "description": "Trade only the London open",
        "markets": ["forex", "indices"],
        "allowed_sessions": ["london"],
        "setup_criteria": "Range break with volume spike",
        "entry_rules": "Enter on first retest",
        "exit_rules": "Trail below structure",
        "stop_loss_rules": "Behind the range low",
        "position_sizing_rules": "Fixed fractional",
        "risk_per_trade_limit": "0.75",
        "daily_loss_limit": "2",
        "max_simultaneous_positions": 3,
    }
    created = client.post(f"{API_PREFIX}/trading-plans", json=payload)
    assert created.status_code == 201, created.text
    plan = created.json()
    assert plan["is_active"] is True
    assert plan["markets"] == ["forex", "indices"]
    assert plan["risk_per_trade_limit"] == "0.75"

    fetched = client.get(f"{API_PREFIX}/trading-plans/{plan['plan_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "London breakout"

    listing = client.get(f"{API_PREFIX}/trading-plans").json()
    assert plan["plan_id"] in [item["plan_id"] for item in listing]

    updated = client.patch(
        f"{API_PREFIX}/trading-plans/{plan['plan_id']}",
        json={"is_active": False, "risk_per_trade_limit": "0.5"},
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False
    assert updated.json()["risk_per_trade_limit"] == "0.5"
    assert updated.json()["name"] == "London breakout"  # untouched

    active_only = client.get(
        f"{API_PREFIX}/trading-plans", params={"active_only": "true"}
    ).json()
    assert plan["plan_id"] not in [item["plan_id"] for item in active_only]

    deleted = client.delete(f"{API_PREFIX}/trading-plans/{plan['plan_id']}")
    assert deleted.status_code == 204
    assert (
        client.get(f"{API_PREFIX}/trading-plans/{plan['plan_id']}").status_code
        == 404
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "   "},
        {"name": "plan", "risk_per_trade_limit": "-1"},
        {"name": "plan", "daily_loss_limit": "-0.5"},
        {"name": "plan", "max_simultaneous_positions": 0},
        {"name": "plan", "unknown": 1},
    ],
)
def test_invalid_plan_payloads_are_rejected(
    client: Any, payload: dict[str, Any]
) -> None:
    response = client.post(f"{API_PREFIX}/trading-plans", json=payload)
    assert response.status_code == 422


def test_deleting_a_plan_keeps_trade_history(
    client: Any, account: dict[str, Any]
) -> None:
    plan = client.post(
        f"{API_PREFIX}/trading-plans", json={"name": "temporary"}
    ).json()
    trade = create_trade(
        client,
        account["account_id"],
        plan_id=plan["plan_id"],
    )
    assert trade["plan_id"] == plan["plan_id"]

    assert (
        client.delete(f"{API_PREFIX}/trading-plans/{plan['plan_id']}").status_code
        == 204
    )

    remaining = client.get(f"{API_PREFIX}/trades/{trade['trade_id']}").json()
    assert remaining["plan_id"] is None
    assert remaining["net_pnl"] == "197"  # history untouched


# --- journal --------------------------------------------------------------


def test_journal_lifecycle(client: Any, account: dict[str, Any]) -> None:
    trade = create_trade(client, account["account_id"])

    created = client.post(
        f"{API_PREFIX}/journal",
        json={
            "trade_id": trade["trade_id"],
            "pre_trade_thesis": "Higher highs on H1",
            "market_context": "Trend day after CPI",
            "entry_rationale": "Retest of broken level",
            "exit_rationale": "Partial at 2R, runner to target",
            "emotions_before": "calm",
            "emotions_during": "slightly impatient",
            "discipline_score": 4,
            "rule_violations": ["moved stop loss"],
            "lessons_learned": "Let the stop breathe",
            "screenshot_reference": "charts/2026-01-05.png",
            "tags": ["a-plus"],
        },
    )
    assert created.status_code == 201, created.text
    entry = created.json()
    assert entry["discipline_score"] == 4
    assert entry["rule_violations"] == ["moved stop loss"]
    assert entry["trade_id"] == trade["trade_id"]

    # One entry per trade.
    duplicate = client.post(
        f"{API_PREFIX}/journal",
        json={"trade_id": trade["trade_id"], "discipline_score": 3},
    )
    assert duplicate.status_code == 409

    listed = client.get(
        f"{API_PREFIX}/journal", params={"trade_id": trade["trade_id"]}
    ).json()
    assert len(listed) == 1

    updated = client.patch(
        f"{API_PREFIX}/journal/{entry['entry_id']}",
        json={"discipline_score": 5, "rule_violations": []},
    )
    assert updated.status_code == 200
    assert updated.json()["discipline_score"] == 5
    assert updated.json()["rule_violations"] == []
    assert updated.json()["pre_trade_thesis"] == "Higher highs on H1"

    assert (
        client.delete(f"{API_PREFIX}/journal/{entry['entry_id']}").status_code
        == 204
    )
    assert (
        client.get(f"{API_PREFIX}/journal/{entry['entry_id']}").status_code
        == 404
    )


def test_journal_unknown_trade(client: Any) -> None:
    response = client.post(
        f"{API_PREFIX}/journal",
        json={
            "trade_id": "00000000-0000-0000-0000-000000000000",
            "discipline_score": 3,
        },
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"discipline_score": 0},
        {"discipline_score": 6},
        {"discipline_score": 3, "unknown": True},
    ],
)
def test_invalid_journal_payloads_are_rejected(
    client: Any, account: dict[str, Any], payload: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"])
    body = {"trade_id": trade["trade_id"], **payload}
    response = client.post(f"{API_PREFIX}/journal", json=body)
    assert response.status_code == 422


def test_journal_without_content_is_rejected(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"])
    response = client.post(
        f"{API_PREFIX}/journal", json={"trade_id": trade["trade_id"]}
    )
    assert response.status_code == 422


def test_deleting_a_trade_removes_its_journal_entry(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"])
    entry = client.post(
        f"{API_PREFIX}/journal",
        json={"trade_id": trade["trade_id"], "discipline_score": 3},
    ).json()

    assert (
        client.delete(
            f"{API_PREFIX}/trades/{trade['trade_id']}",
            params={"force": "true"},
        ).status_code
        == 204
    )
    assert (
        client.get(f"{API_PREFIX}/journal/{entry['entry_id']}").status_code
        == 404
    )


# --- tags -----------------------------------------------------------------


def test_tags_are_listed_with_counts(
    client: Any, account: dict[str, Any]
) -> None:
    # Tags are shared across accounts, so this test uses unique names to
    # stay independent of what other tests created.
    from uuid import uuid4

    suffix = uuid4().hex[:8]
    first = f"breakout-{suffix}"
    second = f"a-plus-{suffix}"

    account_id = account["account_id"]
    create_trade(client, account_id, tags=[first, second])
    create_trade(client, account_id, tags=[first])

    response = client.get(f"{API_PREFIX}/tags")
    assert response.status_code == 200
    by_name = {tag["name"]: tag for tag in response.json()}

    assert by_name[first]["trade_count"] == 2
    assert by_name[first]["kind"] == "custom"
    assert by_name[second]["trade_count"] == 1

    custom_only = client.get(
        f"{API_PREFIX}/tags", params={"kind": "custom"}
    ).json()
    assert len(custom_only) == len(response.json())

    invalid = client.get(f"{API_PREFIX}/tags", params={"kind": "nonsense"})
    assert invalid.status_code == 422


def test_updating_tags_replaces_them(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"], tags=["old"])

    updated = client.patch(
        f"{API_PREFIX}/trades/{trade['trade_id']}",
        json={"tags": ["new-one"]},
    )
    assert updated.status_code == 200
    assert updated.json()["tags"] == ["new-one"]

    filtered = client.get(
        f"{API_PREFIX}/trades",
        params={"account_id": account["account_id"], "tag": "old"},
    ).json()
    assert filtered["total"] == 0
