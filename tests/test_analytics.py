"""Analytics tests with a deterministic dataset.

Five closed trades whose expected values are computed by hand::

    #  net   risk   exit day
    1  +100   50     2026-01-05
    2   -50   50     2026-01-06
    3     0   50     2026-01-07
    4   -30   20     2026-01-08
    5   +20   20     2026-01-09

=> wins 2, losses 2, break-even 1, win rate 40%,
   gross profit 120, gross loss 80, net 40, profit factor 1.5,
   expectancy 8, total R 0.5 (2 - 1 + 0 - 1.5 + 1), average R 0.1,
   equity curve 100, 50, 50, 20, 40 => max drawdown 80.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import API_PREFIX, create_trade

SPECS = [
    # gross, risk, entry, exit, symbol, direction, strategy, session, setup
    (
        "100", "50", "2026-01-05T10:00:00Z", "2026-01-05T12:00:00Z",
        "EURUSD", "BUY", "trend", "london", "breakout",
    ),
    (
        "-50", "50", "2026-01-06T10:00:00Z", "2026-01-06T12:00:00Z",
        "EURUSD", "SELL", "trend", "london", "reversal",
    ),
    (
        "0", "50", "2026-01-07T10:00:00Z", "2026-01-07T12:00:00Z",
        "EURUSD", "BUY", "trend", "london", "breakout",
    ),
    (
        "-30", "20", "2026-01-08T10:00:00Z", "2026-01-08T12:00:00Z",
        "XAUUSD", "BUY", "scalp", "newyork", "breakout",
    ),
    (
        "20", "20", "2026-01-09T10:00:00Z", "2026-01-09T12:00:00Z",
        "XAUUSD", "SELL", "scalp", "newyork", "reversal",
    ),
]


@pytest.fixture()
def analyzed(client: Any, account: dict[str, Any]) -> dict[str, Any]:
    """An account holding the five deterministic trades."""
    account_id = account["account_id"]
    for gross, risk, entry, exit_, symbol, direction, strategy, session, setup in SPECS:
        create_trade(
            client,
            account_id,
            symbol=symbol,
            direction=direction,
            gross_pnl=gross,
            commission="0",
            swap="0",
            initial_risk_amount=risk,
            entry_time=entry,
            exit_time=exit_,
            strategy_name=strategy,
            session=session,
            setup_name=setup,
        )
    return account


def _get(client: Any, path: str, **params: Any) -> Any:
    response = client.get(f"{API_PREFIX}/analytics/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _scope(account: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"account_id": account["account_id"], **extra}


def test_overview_matches_hand_computed_values(
    client: Any, analyzed: dict[str, Any]
) -> None:
    data = _get(client, "overview", **_scope(analyzed))

    assert data["total_trades"] == 5
    assert data["closed_trades"] == 5
    assert data["trades_with_pnl"] == 5
    assert data["winning_trades"] == 2
    assert data["losing_trades"] == 2
    assert data["breakeven_trades"] == 1
    assert data["win_rate"] == "40"
    assert data["gross_profit"] == "120"
    assert data["gross_loss"] == "80"
    assert data["net_pnl"] == "40"
    assert data["profit_factor"] == "1.5"
    assert data["expectancy"] == "8"
    assert data["average_win"] == "60"
    assert data["average_loss"] == "40"
    assert data["largest_win"] == "100"
    assert data["largest_loss"] == "-50"
    assert data["total_realized_r"] == "0.5"
    assert data["average_realized_r"] == "0.1"
    assert data["trades_with_realized_r"] == 5
    assert data["max_consecutive_wins"] == 1
    assert data["max_consecutive_losses"] == 1
    assert data["max_drawdown"] == "80"
    # 80 relative to the peak equity of 100100 (initial 100000 + 100)
    assert abs(float(data["max_drawdown_percentage"]) - (80 / 100100 * 100)) < 1e-9


def test_pnl_breakdown_counts_costs_once(
    client: Any, analyzed: dict[str, Any]
) -> None:
    data = _get(client, "pnl", **_scope(analyzed))
    assert data["trades"] == 5
    assert data["gross_profit"] == "120"
    assert data["gross_loss"] == "80"
    assert data["net_pnl"] == "40"
    assert data["total_commission"] == "0"
    assert data["total_swap"] == "0"
    assert data["profit_factor"] == "1.5"
    assert data["expectancy"] == "8"


def test_daily_and_monthly_series(
    client: Any, analyzed: dict[str, Any]
) -> None:
    daily = _get(client, "daily", **_scope(analyzed))
    assert [point["period"] for point in daily] == [
        "2026-01-05",
        "2026-01-06",
        "2026-01-07",
        "2026-01-08",
        "2026-01-09",
    ]
    assert [point["net_pnl"] for point in daily] == [
        "100",
        "-50",
        "0",
        "-30",
        "20",
    ]
    assert [point["cumulative_pnl"] for point in daily] == [
        "100",
        "50",
        "50",
        "20",
        "40",
    ]

    monthly = _get(client, "monthly", **_scope(analyzed))
    assert len(monthly) == 1
    assert monthly[0]["period"] == "2026-01"
    assert monthly[0]["trades"] == 5
    assert monthly[0]["net_pnl"] == "40"


def test_grouping_by_symbol(client: Any, analyzed: dict[str, Any]) -> None:
    data = _get(client, "by-symbol", **_scope(analyzed))
    by_key = {group["key"]: group for group in data}

    assert set(by_key) == {"EURUSD", "XAUUSD"}
    assert by_key["EURUSD"]["trades"] == 3
    assert by_key["EURUSD"]["net_pnl"] == "50"  # 100 - 50 + 0
    assert by_key["EURUSD"]["winning_trades"] == 1
    assert by_key["EURUSD"]["breakeven_trades"] == 1
    assert by_key["XAUUSD"]["trades"] == 2
    assert by_key["XAUUSD"]["net_pnl"] == "-10"  # -30 + 20


def test_grouping_by_strategy_setup_session_direction(
    client: Any, analyzed: dict[str, Any]
) -> None:
    strategies = {g["key"]: g for g in _get(client, "by-strategy", **_scope(analyzed))}
    assert strategies["trend"]["trades"] == 3
    assert strategies["scalp"]["trades"] == 2

    setups = {g["key"]: g for g in _get(client, "by-setup", **_scope(analyzed))}
    assert setups["breakout"]["trades"] == 3
    assert setups["reversal"]["trades"] == 2

    sessions = {g["key"]: g for g in _get(client, "by-session", **_scope(analyzed))}
    assert sessions["london"]["net_pnl"] == "50"
    assert sessions["newyork"]["net_pnl"] == "-10"

    directions = {g["key"]: g for g in _get(client, "by-direction", **_scope(analyzed))}
    assert directions["BUY"]["net_pnl"] == "70"  # 100 + 0 - 30
    assert directions["SELL"]["net_pnl"] == "-30"  # -50 + 20


def test_grouping_by_weekday(client: Any, analyzed: dict[str, Any]) -> None:
    data = _get(client, "by-weekday", **_scope(analyzed))
    # Five consecutive entry days => five distinct weekdays.
    assert len(data) == 5
    assert sum(float(group["net_pnl"]) for group in data) == 40.0
    assert all(group["key"] for group in data)


def test_drawdown_reports_curve_and_trade_level_loss(
    client: Any, analyzed: dict[str, Any]
) -> None:
    data = _get(client, "drawdown", **_scope(analyzed))

    assert data["max_drawdown"] == "80"
    assert data["max_drawdown_start"] is not None
    assert data["max_drawdown_end"] is not None
    # The trade-level figure is reported separately, never substituted.
    assert data["largest_single_trade_loss"] == "-50"
    assert len(data["curve"]) == 5
    assert data["starting_balance"] == "100000"
    assert data["curve"][-1]["cumulative_pnl"] == "40"


def test_risk_analytics(client: Any, analyzed: dict[str, Any]) -> None:
    data = _get(client, "risk", **_scope(analyzed))

    assert data["trades_with_risk"] == 5
    assert data["total_initial_risk"] == "190"  # 50+50+50+20+20
    assert data["average_initial_risk"] == "38"
    assert data["total_realized_r"] == "0.5"
    assert data["best_r_multiple"] == "2"  # 100 / 50
    assert data["worst_r_multiple"] == "-1.5"  # -30 / 20
    assert data["risk_reward_violations"] == 0  # every trade had R:R 2
    assert data["average_planned_reward_risk"] == "2"
    assert data["open_positions"] == 0


def test_rule_violation_statistics(
    client: Any, analyzed: dict[str, Any]
) -> None:
    trades = client.get(
        f"{API_PREFIX}/trades",
        params={"account_id": analyzed["account_id"], "page_size": 50},
    ).json()["items"]

    created = client.post(
        f"{API_PREFIX}/journal",
        json={
            "trade_id": trades[0]["trade_id"],
            "rule_violations": ["moved stop loss", "over-risked"],
            "discipline_score": 2,
        },
    )
    assert created.status_code == 201, created.text

    client.post(
        f"{API_PREFIX}/journal",
        json={
            "trade_id": trades[1]["trade_id"],
            "rule_violations": ["moved stop loss"],
            "discipline_score": 4,
        },
    )

    report = _get(client, "rule-violations", **_scope(analyzed))
    assert report["journal_entries"] == 2
    assert report["trades_with_violations"] == 2
    assert report["total_violations"] == 3
    assert report["violation_rate"] == "100"
    assert report["most_common_rule"] == "moved stop loss"

    counts = {item["rule"]: item["count"] for item in report["violations"]}
    assert counts == {"moved stop loss": 2, "over-risked": 1}

    # The filter on the trade list agrees with the report.
    flagged = client.get(
        f"{API_PREFIX}/trades",
        params={
            "account_id": analyzed["account_id"],
            "rule_violation": "true",
        },
    ).json()
    assert flagged["total"] == 2


def test_analytics_requires_existing_account(client: Any) -> None:
    response = client.get(
        f"{API_PREFIX}/analytics/overview",
        params={"account_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert response.status_code == 404


def test_analytics_requires_account_id(client: Any) -> None:
    response = client.get(f"{API_PREFIX}/analytics/overview")
    assert response.status_code == 422


def test_empty_account_returns_safe_nulls(client: Any) -> None:
    payload = {"name": "empty account", "currency": "USD"}
    account = client.post(f"{API_PREFIX}/accounts", json=payload).json()

    overview = _get(client, "overview", **_scope(account))
    assert overview["total_trades"] == 0
    assert overview["win_rate"] is None
    assert overview["profit_factor"] is None
    assert overview["expectancy"] is None
    assert overview["largest_win"] is None
    assert overview["max_drawdown"] == "0"
    assert overview["net_pnl"] == "0"

    assert _get(client, "daily", **_scope(account)) == []
    assert _get(client, "by-symbol", **_scope(account)) == []
    assert _get(client, "risk", **_scope(account))["trades_with_risk"] == 0

    report = _get(client, "rule-violations", **_scope(account))
    assert report["violation_rate"] is None
    assert report["violations"] == []


def test_profit_factor_is_null_without_losses(client: Any) -> None:
    """Profit factor is undefined when the denominator is zero."""
    payload = {"name": "all winners", "currency": "USD"}
    account = client.post(f"{API_PREFIX}/accounts", json=payload).json()
    create_trade(
        client,
        account["account_id"],
        gross_pnl="100",
        commission="0",
        swap="0",
    )

    overview = _get(client, "overview", **_scope(account))
    assert overview["profit_factor"] is None
    assert overview["win_rate"] == "100"
    assert overview["max_drawdown"] == "0"


def test_date_range_uses_realization_time(
    client: Any, account: dict[str, Any]
) -> None:
    """A trade opened before the range but closed inside it counts."""
    account_id = account["account_id"]
    create_trade(
        client,
        account_id,
        gross_pnl="60",
        commission="0",
        swap="0",
        entry_time="2026-01-04T22:00:00Z",
        exit_time="2026-01-05T01:00:00Z",
    )
    create_trade(
        client,
        account_id,
        gross_pnl="40",
        commission="0",
        swap="0",
        entry_time="2026-01-05T10:00:00Z",
        exit_time="2026-01-06T10:00:00Z",
    )

    inside = _get(client, "pnl", **_scope(account, start_date="2026-01-05", end_date="2026-01-05"))
    assert inside["trades"] == 1
    assert inside["net_pnl"] == "60"

    full = _get(client, "pnl", **_scope(account, start_date="2026-01-04", end_date="2026-01-07"))
    assert full["trades"] == 2
    assert full["net_pnl"] == "100"


def test_date_range_converts_offsets_to_utc(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    create_trade(
        client,
        account_id,
        gross_pnl="10",
        commission="0",
        swap="0",
        entry_time="2026-01-05T22:00:00Z",
        exit_time="2026-01-05T23:30:00Z",
    )

    # 01:30 on Jan 6 at UTC+2 equals 23:30 on Jan 5 in UTC.
    data = _get(
        client,
        "pnl",
        **_scope(
            account,
            start_date="2026-01-06T01:00:00+02:00",
            end_date="2026-01-06",
        ),
    )
    assert data["trades"] == 1
    assert data["net_pnl"] == "10"

    excluded = _get(
        client,
        "pnl",
        **_scope(account, start_date="2026-01-06", end_date="2026-01-07"),
    )
    assert excluded["trades"] == 0
