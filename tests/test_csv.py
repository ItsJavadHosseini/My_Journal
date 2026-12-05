"""CSV import/export tests: format, validation, dedup, rollback."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

import pytest

from tests.conftest import API_PREFIX, create_trade

HEADER = (
    "symbol,direction,entry_time,entry_price,position_size,"
    "exit_time,exit_price,gross_pnl,commission,swap,net_pnl,status,tags"
)

GOOD_ROWS = [
    (
        "EURUSD,BUY,2026-02-05T10:00:00,1.1000,0.10,"
        "2026-02-05T12:00:00,1.1100,50,-1,0,,closed,breakout;momentum"
    ),
    (
        "XAUUSD,SELL,2026-02-06T10:00:00,4400.50,0.05,"
        "2026-02-06T11:00:00,4390.00,-25,-0.5,0,,closed,"
    ),
]


def _content(rows: list[str]) -> bytes:
    return (HEADER + "\n" + "\n".join(rows) + "\n").encode("utf-8")


def _upload(client: Any, path: str, content: bytes, **params: Any) -> Any:
    return client.post(
        f"{API_PREFIX}{path}",
        params=params,
        files={"file": ("trades.csv", content, "text/csv")},
    )


def _count(client: Any, account_id: str) -> int:
    response = client.get(
        f"{API_PREFIX}/trades", params={"account_id": account_id}
    )
    assert response.status_code == 200
    return response.json()["total"]


# --- export ---------------------------------------------------------------


def test_export_uses_the_documented_columns(
    client: Any, account: dict[str, Any]
) -> None:
    from trading_journal.services.csv_service import EXPORT_COLUMNS

    create_trade(client, account["account_id"], gross_pnl="100")

    response = client.get(
        f"{API_PREFIX}/trades/export",
        params={"account_id": account["account_id"]},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]

    reader = csv.reader(io.StringIO(response.text))
    rows = list(reader)
    assert rows[0] == list(EXPORT_COLUMNS)
    assert len(rows) == 2  # header + one trade

    exported = dict(zip(rows[0], rows[1]))
    assert exported["symbol"] == "EURUSD"
    # gross 100 minus commission 2 minus swap 1
    assert exported["net_pnl"] == "97"
    assert exported["status"] == "closed"
    assert exported["entry_time"] == "2026-01-05T10:00:00+00:00"
    assert exported["account_id"] == account["account_id"]


def test_export_respects_filters(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    create_trade(
        client, account_id, entry_time="2026-03-01T10:00:00Z",
        exit_time="2026-03-01T11:00:00Z",
    )
    create_trade(
        client, account_id, entry_time="2026-04-01T10:00:00Z",
        exit_time="2026-04-01T11:00:00Z",
    )

    response = client.get(
        f"{API_PREFIX}/trades/export",
        params={
            "account_id": account_id,
            "start_date": "2026-04-01",
            "end_date": "2026-04-01",
        },
    )
    rows = list(csv.reader(io.StringIO(response.text)))
    assert len(rows) == 2  # header + one matching trade


# --- import ---------------------------------------------------------------


def test_preview_validates_without_writing(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    response = _upload(
        client, "/trades/import/preview", _content(GOOD_ROWS), account_id=account_id
    )
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["committed"] is False
    assert body["rows_read"] == 2
    assert body["valid_rows"] == 2
    assert body["invalid_rows"] == 0
    assert body["errors"] == []
    assert len(body["trades"]) == 2
    assert _count(client, account_id) == 0  # nothing was written


def test_import_creates_trades_with_derived_values(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    response = _upload(
        client, "/trades/import", _content(GOOD_ROWS), account_id=account_id
    )
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["committed"] is True
    assert body["imported"] == 2
    assert body["skipped"] == 0
    assert _count(client, account_id) == 2

    listing = client.get(
        f"{API_PREFIX}/trades", params={"account_id": account_id}
    ).json()["items"]
    by_symbol = {trade["symbol"]: trade for trade in listing}

    assert by_symbol["EURUSD"]["net_pnl"] == "49"  # 50 - 1
    assert by_symbol["XAUUSD"]["net_pnl"] == "-25.5"  # -25 - 0.5
    assert sorted(by_symbol["EURUSD"]["tags"]) == ["breakout", "momentum"]
    # Naive timestamps are interpreted as UTC.
    entry = datetime.fromisoformat(
        str(by_symbol["EURUSD"]["entry_time"]).replace("Z", "+00:00")
    )
    assert entry == datetime(2026, 2, 5, 10, 0, tzinfo=timezone.utc)


def test_invalid_rows_reject_the_whole_import(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    rows = [GOOD_ROWS[0], GOOD_ROWS[0].replace("1.1000", "not-a-number")]

    response = _upload(client, "/trades/import", _content(rows), account_id=account_id)
    assert response.status_code == 422

    errors = response.json()["error"]["details"]["errors"]
    assert any(
        error["row"] == 2 and error["column"] == "entry_price"
        for error in errors
    ), errors
    # Transactional: nothing was written.
    assert _count(client, account_id) == 0


def test_skip_invalid_imports_the_good_rows(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    rows = [GOOD_ROWS[0], "XAUUSD,SHORT,2026-02-06T10:00:00,4400,0.05,,,,,,,,,"]

    response = _upload(
        client,
        "/trades/import",
        _content(rows),
        account_id=account_id,
        skip_invalid="true",
    )
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["imported"] == 1
    assert body["invalid_rows"] == 1
    assert body["errors"]
    assert _count(client, account_id) == 1


def test_missing_required_column_is_rejected(
    client: Any, account: dict[str, Any]
) -> None:
    content = b"symbol,direction\nEURUSD,BUY\n"
    response = _upload(
        client, "/trades/import", content, account_id=account["account_id"]
    )
    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert "entry_time" in details["missing_columns"]


def test_non_utf8_file_is_rejected(
    client: Any, account: dict[str, Any]
) -> None:
    response = _upload(
        client,
        "/trades/import",
        b"\xff\xfe\x00garbage",
        account_id=account["account_id"],
    )
    assert response.status_code == 422


def test_oversized_upload_is_rejected(
    client: Any, account: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from trading_journal.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_csv_upload_bytes", 10)

    response = _upload(
        client,
        "/trades/import",
        _content(GOOD_ROWS),
        account_id=account["account_id"],
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_account_id_column_is_used_when_not_in_query(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    rows = [GOOD_ROWS[0]]
    content = (
        ("account_id," + HEADER) + "\n"
        + (account_id + "," + GOOD_ROWS[0]) + "\n"
    ).encode("utf-8")

    response = _upload(client, "/trades/import", content)
    assert response.status_code == 200, response.text
    assert response.json()["imported"] == 1
    assert _count(client, account_id) == 1


# --- deduplication --------------------------------------------------------


def test_duplicate_rows_in_the_same_file(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    content = _content([GOOD_ROWS[0], GOOD_ROWS[0]])

    preview = _upload(
        client, "/trades/import/preview", content, account_id=account_id
    ).json()
    assert preview["duplicate_rows"] == 1
    assert "inside this file" in preview["duplicates"][0]["reason"]

    imported = _upload(
        client,
        "/trades/import",
        content,
        account_id=account_id,
        dedupe_strategy="skip",
    ).json()
    assert imported["imported"] == 1
    assert imported["skipped"] == 1
    assert _count(client, account_id) == 1


def test_duplicate_strategy_error_rejects_the_file(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    response = _upload(
        client,
        "/trades/import",
        _content(GOOD_ROWS),
        account_id=account_id,
    )
    assert response.status_code == 200

    again = _upload(
        client,
        "/trades/import",
        _content(GOOD_ROWS),
        account_id=account_id,
        dedupe_strategy="error",
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "conflict"
    assert _count(client, account_id) == 2


def test_reimporting_the_same_file_skips_everything(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    content = _content(GOOD_ROWS)

    first = _upload(client, "/trades/import", content, account_id=account_id)
    assert first.status_code == 200

    second = _upload(
        client, "/trades/import", content, account_id=account_id
    ).json()
    assert second["imported"] == 0
    assert second["skipped"] == 2
    assert second["duplicate_rows"] == 2
    assert _count(client, account_id) == 2


def test_duplicate_strategy_replace_overwrites(
    client: Any, account: dict[str, Any]
) -> None:
    account_id = account["account_id"]
    content = _content([GOOD_ROWS[0]])

    _upload(client, "/trades/import", content, account_id=account_id)
    replaced = _upload(
        client,
        "/trades/import",
        content,
        account_id=account_id,
        dedupe_strategy="replace",
    ).json()

    assert replaced["replaced"] == 1
    assert replaced["imported"] == 1
    assert _count(client, account_id) == 1


def test_import_into_a_different_account_from_export(
    client: Any, account: dict[str, Any]
) -> None:
    """Round trip: an exported file imports cleanly elsewhere."""
    source_id = account["account_id"]
    create_trade(client, source_id, gross_pnl="100", commission="0", swap="0")
    create_trade(
        client,
        source_id,
        gross_pnl="-30",
        commission="0",
        swap="0",
        entry_time="2026-01-05T14:00:00Z",
        exit_time="2026-01-05T15:00:00Z",
    )

    exported = client.get(
        f"{API_PREFIX}/trades/export", params={"account_id": source_id}
    ).text

    target = client.post(
        f"{API_PREFIX}/accounts", json={"name": "second journal", "currency": "USD"}
    ).json()

    response = _upload(
        client,
        "/trades/import",
        exported.encode("utf-8"),
        account_id=target["account_id"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["imported"] == 2
    assert _count(client, target["account_id"]) == 2

    # Derived values survived the round trip.
    nets = sorted(
        trade["net_pnl"]
        for trade in client.get(
            f"{API_PREFIX}/trades",
            params={"account_id": target["account_id"]},
        ).json()["items"]
    )
    assert nets == ["-30", "100"]


# --- numeric parsing ------------------------------------------------------


def test_decimal_comma_is_rejected_instead_of_reinterpreted(
    client: Any, account: dict[str, Any]
) -> None:
    """A European decimal must never be silently read as a different number.

    ``"1,5"`` used to have its comma deleted and become ``15``.
    """
    account_id = account["account_id"]
    # Quoted so the comma stays inside one field, as a real export would be.
    row = (
        'EURUSD,BUY,2026-02-05T10:00:00,1.1000,"1,5",'
        "2026-02-05T12:00:00,1.1100,50,-1,0,,closed,"
    )
    content = _content([row])

    preview = _upload(
        client, "/trades/import/preview", content, account_id=account_id
    ).json()
    assert preview["valid_rows"] == 0
    assert preview["invalid_rows"] == 1

    error = preview["errors"][0]
    assert error["column"] == "position_size"
    assert "decimal separator" in error["message"]

    rejected = _upload(
        client, "/trades/import", content, account_id=account_id
    )
    assert rejected.status_code == 422
    assert _count(client, account_id) == 0  # nothing was written


def test_unambiguous_thousands_separator_is_still_accepted(
    client: Any, account: dict[str, Any]
) -> None:
    """Strictly grouped thousands before a dot remain supported."""
    account_id = account["account_id"]
    row = (
        'EURUSD,BUY,2026-02-05T10:00:00,"1,234.50",0.10,'
        "2026-02-05T12:00:00,1.2400,50,0,0,,closed,"
    )

    preview = _upload(
        client, "/trades/import/preview", _content([row]), account_id=account_id
    ).json()
    assert preview["errors"] == []
    assert preview["valid_rows"] == 1

    imported = _upload(
        client, "/trades/import", _content([row]), account_id=account_id
    )
    assert imported.status_code == 200, imported.text

    trade = client.get(
        f"{API_PREFIX}/trades", params={"account_id": account_id}
    ).json()["items"][0]
    assert trade["entry_price"] == "1234.5"


# --- cancelled trades -----------------------------------------------------


def test_cancelled_trades_survive_export_and_reimport(
    client: Any, account: dict[str, Any]
) -> None:
    """A journal containing a cancelled trade must round trip."""
    source_id = account["account_id"]
    create_trade(client, source_id, gross_pnl="100", commission="0", swap="0")

    planned = client.post(
        f"{API_PREFIX}/trades",
        json={
            "account_id": source_id,
            "symbol": "GBPUSD",
            "direction": "SELL",
            "position_size": "0.5",
            "entry_time": "2026-02-07T09:00:00Z",
            "entry_price": "1.2500",
            "status": "planned",
        },
    )
    assert planned.status_code == 201, planned.text

    cancelled = client.post(
        f"{API_PREFIX}/trades/{planned.json()['trade_id']}/cancel"
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    exported = client.get(
        f"{API_PREFIX}/trades/export", params={"account_id": source_id}
    ).text
    assert "cancelled" in exported

    target = client.post(
        f"{API_PREFIX}/accounts",
        json={"name": "restore target", "currency": "USD"},
    ).json()

    preview = _upload(
        client,
        "/trades/import/preview",
        exported.encode("utf-8"),
        account_id=target["account_id"],
    ).json()
    assert preview["invalid_rows"] == 0, preview["errors"]
    assert sorted(item["status"] for item in preview["trades"]) == [
        "cancelled",
        "closed",
    ]

    response = _upload(
        client,
        "/trades/import",
        exported.encode("utf-8"),
        account_id=target["account_id"],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["imported"] == 2
    assert body["invalid_rows"] == 0

    trades = client.get(
        f"{API_PREFIX}/trades", params={"account_id": target["account_id"]}
    ).json()["items"]
    by_status = {trade["status"]: trade for trade in trades}
    assert set(by_status) == {"closed", "cancelled"}

    restored = by_status["cancelled"]
    assert restored["symbol"] == "GBPUSD"
    assert restored["exit_time"] is None
    assert restored["net_pnl"] is None
