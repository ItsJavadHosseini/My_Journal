"""Trade API tests: CRUD, filtering, state transitions, validation."""

from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import API_PREFIX, create_trade, make_trade_payload

PLANNED_PAYLOAD = {
    "symbol": "EURUSD",
    "direction": "BUY",
    "position_size": "0.1",
    "entry_time": "2026-01-05T10:00:00Z",
    "entry_price": "1.1000",
    "stop_loss": "1.0900",
    "take_profit": "1.1200",
    "status": "planned",
}


def _planned_trade(client: Any, account_id: str) -> dict[str, Any]:
    payload = dict(PLANNED_PAYLOAD)
    payload["account_id"] = account_id
    response = client.post(f"{API_PREFIX}/trades", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


# --- create ---------------------------------------------------------------


def test_create_closed_trade_derives_metrics(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"])

    assert trade["status"] == "closed"
    assert trade["direction"] == "BUY"
    # 200 gross + (-2) commission + (-1) swap
    assert trade["net_pnl"] == "197"
    assert trade["gross_pnl"] == "200"
    # realized R = 197 / 100
    assert trade["realized_r_multiple"] == "1.97"
    # planned R:R = |1.12 - 1.10| / |1.10 - 1.09| = 2
    assert trade["planned_reward_risk_ratio"] == "2"
    # risk % = 100 / (100000 + 0 realized) * 100
    assert trade["risk_percentage"] == "0.1"
    # serialized as an exact decimal string, never a float
    assert isinstance(trade["net_pnl"], str)


def test_create_open_trade_has_no_pnl(
    client: Any, account: dict[str, Any]
) -> None:
    payload = make_trade_payload(
        account["account_id"],
        status="open",
        exit_time=None,
        exit_price=None,
        gross_pnl=None,
        net_pnl=None,
        initial_risk_amount=None,
    )
    response = client.post(f"{API_PREFIX}/trades", json=payload)
    assert response.status_code == 201, response.text
    trade = response.json()
    assert trade["status"] == "open"
    assert trade["exit_time"] is None
    assert trade["net_pnl"] is None
    assert trade["realized_r_multiple"] is None


def test_create_rejects_conflicting_client_net_pnl(
    client: Any, account: dict[str, Any]
) -> None:
    payload = make_trade_payload(
        account["account_id"], gross_pnl="200", net_pnl="500"
    )
    response = client.post(f"{API_PREFIX}/trades", json=payload)
    assert response.status_code == 422


def test_create_rejects_closed_without_exit(
    client: Any, account: dict[str, Any]
) -> None:
    payload = make_trade_payload(
        account["account_id"],
        status="closed",
        exit_time=None,
        exit_price=None,
    )
    response = client.post(f"{API_PREFIX}/trades", json=payload)
    assert response.status_code == 422


def test_create_rejects_exit_before_entry(
    client: Any, account: dict[str, Any]
) -> None:
    payload = make_trade_payload(
        account["account_id"],
        exit_time="2026-01-05T09:00:00Z",
        exit_price="1.11",
    )
    response = client.post(f"{API_PREFIX}/trades", json=payload)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "overrides",
    [
        {"position_size": "0"},
        {"position_size": "-1"},
        {"entry_price": "0"},
        {"direction": "LONG"},
        {"status": "cancelled"},
        {"gross_pnl": "10"},  # P&L on an open trade
    ],
)
def test_invalid_trade_payloads_are_rejected(
    client: Any, account: dict[str, Any], overrides: dict[str, Any]
) -> None:
    payload = make_trade_payload(
        account["account_id"],
        status="open",
        exit_time=None,
        exit_price=None,
        gross_pnl=None,
        initial_risk_amount=None,
    )
    payload.update(overrides)
    response = client.post(f"{API_PREFIX}/trades", json=payload)
    assert response.status_code == 422, response.text


def test_unknown_account_is_rejected(client: Any) -> None:
    payload = make_trade_payload("00000000-0000-0000-0000-000000000000")
    response = client.post(f"{API_PREFIX}/trades", json=payload)
    assert response.status_code == 404


def test_unknown_plan_is_rejected(
    client: Any, account: dict[str, Any]
) -> None:
    payload = make_trade_payload(
        account["account_id"],
        plan_id="00000000-0000-0000-0000-000000000000",
    )
    response = client.post(f"{API_PREFIX}/trades", json=payload)
    assert response.status_code == 404


def test_closed_account_rejects_new_trades(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    client.patch(
        f"{API_PREFIX}/accounts/{account_id}", json={"status": "closed"}
    )
    response = client.post(
        f"{API_PREFIX}/trades", json=make_trade_payload(account_id)
    )
    assert response.status_code == 409


# --- read / update --------------------------------------------------------


def test_get_trade_and_404(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"])
    fetched = client.get(f"{API_PREFIX}/trades/{trade['trade_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["trade_id"] == trade["trade_id"]

    missing = client.get(
        f"{API_PREFIX}/trades/00000000-0000-0000-0000-000000000000"
    )
    assert missing.status_code == 404


def test_partial_update_and_account_id_is_immutable(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"])

    response = client.patch(
        f"{API_PREFIX}/trades/{trade['trade_id']}",
        json={"setup_name": "breakout", "strategy_name": "trend-following"},
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["setup_name"] == "breakout"
    assert updated["strategy_name"] == "trend-following"
    assert updated["symbol"] == "EURUSD"  # untouched

    # The owning account cannot be moved through PATCH.
    moving = client.patch(
        f"{API_PREFIX}/trades/{trade['trade_id']}",
        json={"account_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert moving.status_code == 422


def test_update_recomputes_derived_metrics(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(
        client, account["account_id"], commission="0", swap="0"
    )
    assert trade["net_pnl"] == "200"

    response = client.patch(
        f"{API_PREFIX}/trades/{trade['trade_id']}",
        json={"gross_pnl": "150", "commission": "-5"},
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["net_pnl"] == "145"
    # R = 145 / 100 (initial_risk_amount unchanged)
    assert updated["realized_r_multiple"] == "1.45"


def test_update_rejects_inconsistent_derived_value(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"])
    response = client.patch(
        f"{API_PREFIX}/trades/{trade['trade_id']}",
        json={"realized_r_multiple": "9"},
    )
    assert response.status_code == 422


# --- lifecycle ------------------------------------------------------------


def test_planned_open_close_flow(
    client: Any, account: dict[str, Any]
) -> None:
    trade = _planned_trade(client, account["account_id"])
    trade_id = trade["trade_id"]
    assert trade["status"] == "planned"

    opened = client.patch(
        f"{API_PREFIX}/trades/{trade_id}", json={"status": "open"}
    )
    assert opened.status_code == 200
    assert opened.json()["status"] == "open"

    closed = client.post(
        f"{API_PREFIX}/trades/{trade_id}/close",
        json={
            "exit_time": "2026-01-05T12:00:00Z",
            "exit_price": "1.1150",
            "gross_pnl": "150",
            "commission": "-1",
        },
    )
    assert closed.status_code == 200, closed.text
    body = closed.json()
    assert body["status"] == "closed"
    assert body["net_pnl"] == "149"

    # A closed trade cannot be closed again.
    again = client.post(
        f"{API_PREFIX}/trades/{trade_id}/close",
        json={"exit_time": "2026-01-05T13:00:00Z", "exit_price": "1.1200"},
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "conflict"

    # ...nor cancelled.
    cancel = client.post(f"{API_PREFIX}/trades/{trade_id}/cancel")
    assert cancel.status_code == 409


def test_close_requires_open_status(
    client: Any, account: dict[str, Any]
) -> None:
    trade = _planned_trade(client, account["account_id"])
    response = client.post(
        f"{API_PREFIX}/trades/{trade['trade_id']}/close",
        json={"exit_time": "2026-01-05T12:00:00Z", "exit_price": "1.12"},
    )
    assert response.status_code == 409


def test_close_rejects_exit_before_entry(
    client: Any, account: dict[str, Any]
) -> None:
    trade = _planned_trade(client, account["account_id"])
    client.patch(
        f"{API_PREFIX}/trades/{trade['trade_id']}", json={"status": "open"}
    )
    response = client.post(
        f"{API_PREFIX}/trades/{trade['trade_id']}/close",
        json={"exit_time": "2026-01-05T09:00:00Z", "exit_price": "1.12"},
    )
    assert response.status_code == 422


def test_patch_cannot_close_directly(
    client: Any, account: dict[str, Any]
) -> None:
    trade = create_trade(client, account["account_id"])
    response = client.patch(
        f"{API_PREFIX}/trades/{trade['trade_id']}", json={"status": "closed"}
    )
    assert response.status_code == 409
    assert "/close" in response.json()["error"]["message"]


def test_cancel_planned_and_open_trades(
    client: Any, account: dict[str, Any]
) -> None:
    planned = _planned_trade(client, account["account_id"])
    cancelled = client.post(
        f"{API_PREFIX}/trades/{planned['trade_id']}/cancel",
        params={"reason": "setup disappeared"},
    )
    assert cancelled.status_code == 200
    body = cancelled.json()
    assert body["status"] == "cancelled"
    assert "setup disappeared" in body["execution_notes"]

    again = client.post(
        f"{API_PREFIX}/trades/{planned['trade_id']}/cancel"
    )
    assert again.status_code == 409


def test_delete_guards_live_and_realized_trades(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]

    planned = _planned_trade(client, account_id)
    closed = create_trade(client, account_id)

    # Closed trades need force=true.
    refused = client.delete(f"{API_PREFIX}/trades/{closed['trade_id']}")
    assert refused.status_code == 409

    allowed = client.delete(
        f"{API_PREFIX}/trades/{closed['trade_id']}", params={"force": "true"}
    )
    assert allowed.status_code == 204
    assert (
        client.get(
            f"{API_PREFIX}/trades/{closed['trade_id']}"
        ).status_code
        == 404
    )

    # Planned trades can be deleted directly.
    ok = client.delete(f"{API_PREFIX}/trades/{planned['trade_id']}")
    assert ok.status_code == 204


# --- listing / filtering --------------------------------------------------


@pytest.fixture()
def trade_set(client: Any, account: dict[str, Any]) -> list[dict[str, Any]]:
    """Three deterministic trades with different attributes."""
    account_id = account["account_id"]
    return [
        create_trade(
            client,
            account_id,
            symbol="EURUSD",
            direction="BUY",
            gross_pnl="100",
            commission="0",
            swap="0",
            entry_time="2026-01-05T10:00:00Z",
            exit_time="2026-01-05T11:00:00Z",
            strategy_name="trend",
            session="london",
            tags=["breakout"],
        ),
        create_trade(
            client,
            account_id,
            symbol="EURUSD",
            direction="SELL",
            gross_pnl="-50",
            commission="0",
            swap="0",
            entry_time="2026-01-06T10:00:00Z",
            exit_time="2026-01-06T11:00:00Z",
            strategy_name="range",
            session="asia",
            tags=["reversal"],
        ),
        create_trade(
            client,
            account_id,
            symbol="XAUUSD",
            direction="BUY",
            gross_pnl="25",
            commission="0",
            swap="0",
            entry_time="2026-01-07T10:00:00Z",
            exit_time="2026-01-07T11:00:00Z",
            strategy_name="trend",
            session="newyork",
            tags=["breakout"],
        ),
    ]


def _trades(
    client: Any, account_id: str, **params: Any
) -> dict[str, Any]:
    query = {"account_id": account_id, **params}
    response = client.get(f"{API_PREFIX}/trades", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_list_returns_page_envelope(
    client: Any, account: dict[str, Any], trade_set: list[dict[str, Any]]
) -> None:
    page = _trades(client, account["account_id"], page=1, page_size=2)
    assert page["total"] == 3
    assert page["page"] == 1
    assert page["page_size"] == 2
    assert page["pages"] == 2
    assert len(page["items"]) == 2

    second = _trades(client, account["account_id"], page=2, page_size=2)
    assert len(second["items"]) == 1


def test_page_size_is_capped(
    client: Any, account: dict[str, Any]
) -> None:
    page = _trades(client, account["account_id"], page_size=100000)
    assert page["page_size"] <= 200


def test_filter_by_symbol_and_direction(
    client: Any,
    account: dict[str, Any],
    trade_set: list[dict[str, Any]],
) -> None:
    account_id = account["account_id"]
    assert _trades(client, account_id, symbol="eurusd")["total"] == 2
    assert _trades(client, account_id, symbol="XAUUSD")["total"] == 1
    assert _trades(client, account_id, direction="sell")["total"] == 1


def test_filter_by_status_and_strategy(
    client: Any, account: dict[str, Any], trade_set: list[dict[str, Any]]
) -> None:
    account_id = account["account_id"]
    assert _trades(client, account_id, status="closed")["total"] == 3
    assert _trades(client, account_id, status="open")["total"] == 0
    assert _trades(client, account_id, strategy_name="trend")["total"] == 2
    assert _trades(client, account_id, session="asia")["total"] == 1


def test_filter_by_profitable_and_pnl_range(
    client: Any, account: dict[str, Any], trade_set: list[dict[str, Any]]
) -> None:
    account_id = account["account_id"]

    winners = _trades(client, account_id, profitable="true")
    assert winners["total"] == 2

    losers = _trades(client, account_id, profitable="false")
    assert losers["total"] == 1
    assert losers["items"][0]["net_pnl"] == "-50"

    over_30 = _trades(client, account_id, min_net_pnl="30")
    assert over_30["total"] == 1

    under_30 = _trades(client, account_id, max_net_pnl="30")
    assert under_30["total"] == 2


def test_filter_by_date_range_uses_entry_time(
    client: Any, account: dict[str, Any], trade_set: list[dict[str, Any]]
) -> None:
    account_id = account["account_id"]

    day = _trades(client, account_id, start_date="2026-01-06", end_date="2026-01-06")
    assert day["total"] == 1
    assert day["items"][0]["entry_time"].startswith("2026-01-06")

    span = _trades(
        client, account_id, start_date="2026-01-05", end_date="2026-01-06"
    )
    assert span["total"] == 2


def test_date_range_respects_timezones(
    client: Any, account: dict[str, Any]
) -> None:
    """An instant expressed with an offset maps to the same UTC day."""
    account_id = account["account_id"]
    create_trade(
        client,
        account_id,
        entry_time="2026-01-05T23:30:00Z",
        exit_time="2026-01-05T23:45:00Z",
    )

    inside = _trades(
        client, account_id, start_date="2026-01-05", end_date="2026-01-05"
    )
    assert inside["total"] == 1

    # 01:30 on Jan 6 in UTC+2 is still Jan 5 in UTC.
    offset_query = _trades(
        client,
        account_id,
        start_date="2026-01-05T23:30:00+02:00",
        end_date="2026-01-06",
    )
    assert offset_query["total"] == 1

    excluded = _trades(
        client, account_id, start_date="2026-01-06", end_date="2026-01-07"
    )
    assert excluded["total"] == 0


def test_filter_by_tag(
    client: Any, account: dict[str, Any], trade_set: list[dict[str, Any]]
) -> None:
    account_id = account["account_id"]
    assert _trades(client, account_id, tag="breakout")["total"] == 2
    assert _trades(client, account_id, tag="BREAKOUT")["total"] == 2
    assert _trades(client, account_id, tag="missing")["total"] == 0


def test_list_requires_valid_range(
    client: Any, account: dict[str, Any]
) -> None:
    response = client.get(
        f"{API_PREFIX}/trades",
        params={
            "account_id": account["account_id"],
            "start_date": "2026-02-01",
            "end_date": "2026-01-01",
        },
    )
    assert response.status_code == 422
