"""Account API tests: CRUD, derived balances, stats, equity history."""

from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import API_PREFIX, create_trade


def test_create_account_returns_derived_figures(
    account: dict[str, Any],
) -> None:
    assert account["name"] == "Funded 100k"
    assert account["account_type"] == "prop"
    assert account["status"] == "active"
    assert account["broker_or_prop_firm"] == "FTMO"
    assert account["currency"] == "USD"
    # No trades yet: balance equals the configured initial balance.
    assert account["balance"] == "100000"
    assert account["equity"] == "100000"
    assert account["realized_pnl"] == "0"
    assert account["account_id"]


def test_list_and_get_account(
    client: Any, account: dict[str, Any]
) -> None:
    listing = client.get(f"{API_PREFIX}/accounts")
    assert listing.status_code == 200
    ids = [item["account_id"] for item in listing.json()]
    assert account["account_id"] in ids

    fetched = client.get(
        f"{API_PREFIX}/accounts/{account['account_id']}"
    )
    assert fetched.status_code == 200
    assert fetched.json()["name"] == account["name"]


def test_missing_account_returns_404(client: Any) -> None:
    response = client.get(
        f"{API_PREFIX}/accounts/00000000-0000-0000-0000-000000000000"
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "   "},
        {"name": "valid", "currency": "US"},
        {"name": "valid", "account_type": "gambling"},
        {"name": "valid", "daily_drawdown_limit": "-1"},
        {"name": "valid", "initial_balance": "-5"},
        {"name": "valid", "unknown_field": True},
    ],
)
def test_invalid_account_payloads_are_rejected(
    client: Any, payload: dict[str, Any]
) -> None:
    response = client.post(f"{API_PREFIX}/accounts", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_partial_update_keeps_untouched_fields(
    client: Any, account: dict[str, Any]
) -> None:
    response = client.patch(
        f"{API_PREFIX}/accounts/{account['account_id']}",
        json={"status": "paused", "notes": "resting until Monday"},
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["status"] == "paused"
    assert updated["notes"] == "resting until Monday"
    assert updated["name"] == "Funded 100k"
    assert updated["initial_balance"] == "100000"
    assert updated["daily_drawdown_limit"] == "5"


def test_configuration_change_does_not_rewrite_history(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]

    snapshot = client.post(
        f"{API_PREFIX}/accounts/{account_id}/snapshots",
        json={
            "snapshot_time": "2026-02-01T00:00:00Z",
            "balance": "99000",
            "equity": "99500",
            "note": "end of week",
        },
    )
    assert snapshot.status_code == 201, snapshot.text

    update = client.patch(
        f"{API_PREFIX}/accounts/{account_id}",
        json={"initial_balance": "90000"},
    )
    assert update.status_code == 200
    assert update.json()["balance"] == "90000"

    # The recorded history is untouched by the configuration change.
    stored = client.get(
        f"{API_PREFIX}/accounts/{account_id}/snapshots"
    ).json()
    assert len(stored) == 1
    assert stored[0]["balance"] == "99000"
    assert stored[0]["equity"] == "99500"


def test_snapshot_requires_balance_or_equity(
    client: Any, account: dict[str, Any]
) -> None:
    response = client.post(
        f"{API_PREFIX}/accounts/{account['account_id']}/snapshots",
        json={"snapshot_time": "2026-03-01T00:00:00Z"},
    )
    assert response.status_code == 422


def test_duplicate_snapshot_time_is_rejected(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    payload = {"snapshot_time": "2026-04-01T00:00:00Z", "balance": "100000"}
    first = client.post(f"{API_PREFIX}/accounts/{account_id}/snapshots", json=payload)
    assert first.status_code == 201, first.text
    second = client.post(f"{API_PREFIX}/accounts/{account_id}/snapshots", json=payload)
    assert second.status_code == 422


def test_account_stats_match_known_trades(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    common = {"commission": "0", "swap": "0", "initial_risk_amount": "50"}
    create_trade(client, account_id, gross_pnl="100", exit_price="1.2", **common)
    create_trade(client, account_id, gross_pnl="-50", exit_price="1.0", **common)
    create_trade(client, account_id, gross_pnl="25", exit_price="1.1", **common)

    stats = client.get(f"{API_PREFIX}/accounts/{account_id}/stats").json()

    assert stats["total_trades"] == 3
    assert stats["closed_trades"] == 3
    assert stats["trades_with_pnl"] == 3
    assert stats["winning_trades"] == 2
    assert stats["losing_trades"] == 1
    assert stats["breakeven_trades"] == 0
    assert abs(float(stats["win_rate"]) - 66.6667) < 0.01
    assert stats["gross_profit"] == "125"
    assert stats["gross_loss"] == "50"
    assert stats["net_pnl"] == "75"
    assert stats["profit_factor"] == "2.5"
    assert stats["expectancy"] == "25"
    assert stats["largest_win"] == "100"
    assert stats["largest_loss"] == "-50"
    assert stats["max_drawdown"] == "50"
    # initial balance 100000 + realized 75
    assert stats["balance"] == "100075"
    assert stats["first_trade_at"] is not None


def test_realized_equity_curve(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    create_trade(
        client,
        account_id,
        gross_pnl="100",
        commission="0",
        swap="0",
        entry_time="2026-01-05T10:00:00Z",
        exit_time="2026-01-05T12:00:00Z",
    )
    create_trade(
        client,
        account_id,
        gross_pnl="-40",
        commission="0",
        swap="0",
        entry_time="2026-01-06T10:00:00Z",
        exit_time="2026-01-06T12:00:00Z",
    )

    curve = client.get(f"{API_PREFIX}/accounts/{account_id}/equity-curve").json()
    assert curve["source"] == "realized"
    assert curve["starting_balance"] == "100000"
    assert [point["cumulative_pnl"] for point in curve["points"]] == [
        "100",
        "60",
    ]
    assert curve["points"][0]["balance"] == "100100"
    assert curve["points"][1]["balance"] == "100060"


def test_snapshot_equity_curve(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    for payload in (
        {
            "snapshot_time": "2026-01-31T00:00:00Z",
            "balance": "101000",
            "equity": "101200",
        },
        {
            "snapshot_time": "2026-02-28T00:00:00Z",
            "balance": "99500",
            "equity": "99500",
        },
    ):
        response = client.post(
            f"{API_PREFIX}/accounts/{account_id}/snapshots", json=payload
        )
        assert response.status_code == 201, response.text

    curve = client.get(
        f"{API_PREFIX}/accounts/{account_id}/equity-curve?source=snapshots"
    ).json()
    assert curve["source"] == "snapshots"
    assert [point["balance"] for point in curve["points"]] == [
        "101000",
        "99500",
    ]


def test_stats_reject_inverted_date_range(
    client: Any, account: dict[str, Any]
) -> None:
    response = client.get(
        f"{API_PREFIX}/accounts/{account['account_id']}/stats"
        "?start_date=2026-05-01&end_date=2026-04-01"
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_stats_reject_malformed_date(
    client: Any, account: dict[str, Any]
) -> None:
    response = client.get(
        f"{API_PREFIX}/accounts/{account['account_id']}/stats"
        "?start_date=not-a-date"
    )
    assert response.status_code == 422
