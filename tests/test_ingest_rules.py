"""Synthetic edge cases: F4 (partial close), F5 (malformed variants) and
F6 (allocation family), including the Q13/Q14 acceptance tests T52-T58.

Every fixture is built in-test; the real sample files are never modified.
"""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from uuid import UUID

import pytest
from openpyxl import Workbook

from trading_journal.ingest import (
    IngestError,
    ReconciliationState,
    VolumeBasis,
    VolumeProfile,
    analyse_bytes,
)

ACCOUNT = UUID("00000000-0000-0000-0000-000000000001")

POSITIONS_HEADER = [
    "Time",
    "Position",
    "Symbol",
    "Type",
    "Volume",
    "Price",
    "S / L",
    "T / P",
    "Time",
    "Price",
    "Commission",
    "Swap",
    "Profit",
]

DEALS_HEADER = [
    "Time",
    "Deal",
    "Symbol",
    "Type",
    "Direction",
    "Volume",
    "Price",
    "Order",
    "Commission",
    "Fee",
    "Swap",
    "Profit",
    "Balance",
    "Comment",
]


def position_row(
    ticket: str,
    *,
    symbol: str = "XAUUSD",
    side: str = "buy",
    volume: str = "1.0",
    entry: str = "2026.01.01 10:00:00",
    exit: str = "2026.01.01 12:00:00",
    entry_price: str = "100.0",
    exit_price: str = "110.0",
    sl: str | None = "99.0",
    tp: str | None = "111.0",
    commission: str = "-1.0",
    swap: str = "0.0",
    profit: str = "10.0",
):
    return [
        entry,
        ticket,
        symbol,
        side,
        volume,
        entry_price,
        sl or "",
        tp or "",
        exit,
        exit_price,
        commission,
        swap,
        profit,
    ]


def deal_row(
    deal_id: str,
    *,
    time: str = "2026.01.01 10:00:00",
    symbol: str = "XAUUSD",
    deal_type: str = "buy",
    direction: str = "in",
    volume: str = "1.0",
    price: str = "100.0",
    order: str = "",
    commission: str = "0.0",
    fee: str = "0.0",
    swap: str = "0.0",
    profit: str = "0.0",
    balance: str = "",
    comment: str = "",
    position_id: str | None = None,
):
    row = [
        time,
        deal_id,
        symbol,
        deal_type,
        direction,
        volume,
        price,
        order,
        commission,
        fee,
        swap,
        profit,
        balance,
        comment,
    ]
    if position_id is not None:
        row.append(position_id)
    return row


def entry_deal(
    ticket: str,
    *,
    volume: str = "1.0",
    price: str = "100.0",
    time: str = "2026.01.01 10:00:00",
):
    return deal_row(
        f"E{ticket}",
        time=time,
        deal_type="buy",
        direction="in",
        volume=volume,
        order=ticket,
        price=price,
        commission="-1.0",
    )


def close_deal(
    deal_id: str,
    *,
    time: str = "2026.01.01 11:00:00",
    volume: str = "1.0",
    price: str = "110.0",
    profit: str = "10.0",
    position_id: str | None = None,
):
    return deal_row(
        deal_id,
        time=time,
        deal_type="sell",
        direction="out",
        volume=volume,
        price=price,
        profit=profit,
        position_id=position_id,
    )


def report_rows(
    positions,
    deals,
    *,
    results=None,
    with_position_column: bool = False,
):
    rows = [
        ["Trade History Report"],
        ["Name:", "", "", "Synthetic"],
        ["Account:", "", "", "999001 (USD, Test-Server, demo, Hedge)"],
        ["Company:", "", "", "Synthetic Ltd"],
        ["Date:", "", "", "2026.01.05 12:00"],
        ["Positions"],
        POSITIONS_HEADER,
        *positions,
        ["Orders"],
        [
            "Open Time",
            "Order",
            "Symbol",
            "Type",
            "Volume",
            "Price",
            "S / L",
            "T / P",
            "Time",
            "State",
            "",
            "Comment",
        ],
        ["Deals"],
        DEALS_HEADER + (["Position"] if with_position_column else []),
        *deals,
        ["Balance:", "", "", "1000.0", "", "", "Free Margin:", "", "", "1000.0"],
        ["Equity:", "", "", "1000.0"],
    ]
    if results is not None:
        rows.append(["Results"])
        rows.append(results)
    return rows


def xlsx(rows) -> bytes:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Sheet1"
    for row in rows:
        worksheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def analyse(rows, **kwargs):
    return analyse_bytes(
        xlsx(rows), "synthetic.xlsx", ACCOUNT, **kwargs
    )


def codes(draft):
    return {issue.code for issue in draft.issues}


# ---------------------------------------------------------------------------
# T12-T14: encodings and decimals
# ---------------------------------------------------------------------------


def html_bytes(rows, encoding="cp1252"):
    table = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    text = (
        "<html><body><b>Relevé</b><table>"
        + table
        + "</table></body></html>"
    )
    return text.encode(encoding)


def test_t12_cp1252_fallback():
    rows = report_rows(
        [position_row("5001")],
        [entry_deal("5001"), close_deal("D1")],
    )
    draft = analyse_bytes(
        html_bytes(rows), "synthetic.html", ACCOUNT
    )
    assert draft.file.encoding == "cp1252"
    assert len(draft.trades) == 1


def test_t13_unicode_decimals():
    positions = [
        position_row(
            "5002",
            entry_price="4 413.86",
            exit_price="4 420.00",
            commission="\u22120.35",
            profit="\u221220.90",
        )
    ]
    deals = [
        deal_row(
            "E5002",
            deal_type="buy",
            direction="in",
            order="5002",
            price="4 413.86",
            commission="\u22120.35",
        ),
        close_deal("D1", price="4 420.00", profit="-20.90"),
    ]
    results = [
        "Total Net Profit:",
        "",
        "",
        "-21.25",
        "Gross Profit:",
        "",
        "",
        "0.0",
        "Gross Loss:",
        "",
        "",
        "-21.25",
    ]
    draft = analyse(report_rows(positions, deals, results=results))
    trade = draft.trades[0]
    assert trade.entry_price == Decimal("4413.86")
    assert trade.commission == Decimal("-0.35")
    assert trade.reported_profit == Decimal("-20.90")
    # A U+2212 minus is a sign, never a thousands separator.
    assert trade.gross_pnl == Decimal("-20.90")
    assert trade.net_pnl == Decimal("-21.25")


def test_t14_ambiguous_decimal_is_refused():
    positions = [position_row("5003", volume="1,5")]
    deals = [entry_deal("5003", volume="1.5"), close_deal("D1")]
    with pytest.raises(IngestError) as caught:
        analyse(report_rows(positions, deals))
    assert caught.value.code == "ambiguous_decimal"


# ---------------------------------------------------------------------------
# F4 / T24, T25, T41: partial closes and volume conservation
# ---------------------------------------------------------------------------


def test_t24_t41_partial_close_aggregation():
    positions = [position_row("6001", volume="1.0", profit="13.0")]
    deals = [
        entry_deal("6001"),
        close_deal("C1", time="2026.01.01 10:30:00", volume="0.4", profit="10.0"),
        close_deal("C2", time="2026.01.01 11:00:00", volume="0.4", profit="5.0"),
        close_deal("C3", time="2026.01.01 11:30:00", volume="0.2", profit="-2.0"),
    ]
    results = [
        "Total Net Profit:",
        "",
        "",
        "12.0",
        "Gross Profit:",
        "",
        "",
        "15.0",
        "Gross Loss:",
        "",
        "",
        "-2.0",
    ]
    draft = analyse(
        report_rows(positions, deals, results=results)
    )
    trade = draft.trades[0]
    assert trade.close_count == 3
    assert trade.closed_volume == Decimal("1.0")
    assert trade.volume == Decimal("1.0")
    assert trade.remaining_volume == Decimal("0")
    assert trade.commission == Decimal("-1.0")
    assert trade.net_pnl == Decimal("12.0")


def test_t25_unbalanced_close_is_blocked():
    positions = [position_row("6002", volume="0.5", profit="10.0")]
    deals = [
        entry_deal("6002", volume="0.5"),
        close_deal("C1", volume="1.0", profit="10.0"),
    ]
    draft = analyse(report_rows(positions, deals))
    assert not draft.ok
    assert "partial_close_unbalanced" in codes(draft)
    assert draft.allocation.status == "partial_close_unbalanced"
    assert all(not trade.writable for trade in draft.trades)


# ---------------------------------------------------------------------------
# T22, T26, T27: malformed / failing reports
# ---------------------------------------------------------------------------


def test_t22_duplicate_ticket_in_file():
    positions = [position_row("6003"), position_row("6003")]
    deals = [entry_deal("6003"), close_deal("C1")]
    with pytest.raises(IngestError) as caught:
        analyse(report_rows(positions, deals))
    assert caught.value.code == "duplicate_in_file"


def test_t26_reconciliation_failure_blocks():
    positions = [position_row("6004", profit="10.0")]
    deals = [entry_deal("6004"), close_deal("C1", profit="10.0")]
    results = [
        "Total Net Profit:",
        "",
        "",
        "11.0",
        "Gross Profit:",
        "",
        "",
        "10.0",
        "Gross Loss:",
        "",
        "",
        "0.0",
    ]
    draft = analyse(report_rows(positions, deals, results=results))
    assert not draft.ok
    assert "reconciliation_failed" in codes(draft)
    assert draft.trades_ready == ()


def test_t27_missing_results_is_a_warning():
    positions = [position_row("6005")]
    deals = [entry_deal("6005"), close_deal("C1")]
    draft = analyse(report_rows(positions, deals))
    assert draft.ok
    assert "results_missing" in codes(draft)
    assert draft.trades[0].net_pnl is None
    assert draft.reconciliation_status == "warning"


# ---------------------------------------------------------------------------
# F6 / T45-T58: A1/A2 tiers, global uniqueness, volume semantics
# ---------------------------------------------------------------------------


def test_t45_allocation_tier_a1():
    rows = report_rows(
        [position_row("7001", volume="1.0")],
        [
            entry_deal("7001"),
            close_deal("C1", volume="0.5", price="105.0", position_id="7001"),
            close_deal("C2", volume="0.5", price="110.0", position_id="7001"),
        ],
        with_position_column=True,
    )
    draft = analyse(rows)
    assert draft.allocation.status == "ok"
    assert draft.allocation.method["7001"] == "A1"
    trade = draft.trades[0]
    assert trade.closed_volume == Decimal("1.0")
    assert trade.close_count == 2


def test_t48_one_deal_in_two_windows_is_ambiguous():
    positions = [
        position_row(
            "7002",
            volume="1.0",
            entry="2026.01.01 10:00:00",
            exit="2026.01.01 12:00:00",
        ),
        position_row(
            "7003",
            volume="1.0",
            entry="2026.01.01 11:00:00",
            exit="2026.01.01 13:00:00",
        ),
    ]
    deals = [
        entry_deal("7002"),
        entry_deal("7003", time="2026.01.01 11:00:00"),
        close_deal("C1", time="2026.01.01 11:30:00", volume="0.5"),
    ]
    draft = analyse(report_rows(positions, deals))
    assert "ambiguous_global_allocation" in codes(draft)
    assert draft.allocation.status == "ambiguous_global_allocation"
    assert not draft.ok


def test_t49_contested_single_candidate():
    positions = [position_row("7004", volume="0.5"), position_row("7005", volume="0.5")]
    deals = [
        entry_deal("7004", volume="0.5"),
        entry_deal("7005", volume="0.5"),
        close_deal("C1", volume="0.5"),
    ]
    draft = analyse(report_rows(positions, deals))
    assert draft.allocation.status == "ambiguous_global_allocation"
    contested = draft.allocation.contested
    assert contested["C1"] == ("7004", "7005")


def test_t52_global_contention_reports_both_tickets():
    positions = [
        position_row("7006", volume="1.0"),
        position_row("7007", volume="1.0"),
    ]
    deals = [
        entry_deal("7006"),
        entry_deal("7007"),
        close_deal("C1", volume="0.5"),
    ]
    draft = analyse(report_rows(positions, deals))
    assert draft.allocation.status == "ambiguous_global_allocation"
    assert set(draft.allocation.contested["C1"]) == {"7006", "7007"}
    assert draft.allocation.assignments_found == 2


def test_t53_multiple_global_solutions():
    positions = [
        position_row("7008", volume="0.5"),
        position_row("7009", volume="0.5"),
    ]
    deals = [
        entry_deal("7008", volume="0.5"),
        entry_deal("7009", volume="0.5"),
        close_deal("C1", time="2026.01.01 10:30:00", volume="0.5"),
        close_deal("C2", time="2026.01.01 11:00:00", volume="0.5"),
    ]
    draft = analyse(report_rows(positions, deals))
    assert draft.allocation.status == "ambiguous_global_allocation"
    assert draft.allocation.assignments_found == 2
    assert len(draft.allocation.solutions) == 2


def test_t54_order_dependence_trap_is_still_ambiguous():
    # A greedy pass assigns C1 to 7010 (earliest) and then C2 also to 7010,
    # which "looks unique". The complete space also allows C2 -> 7011.
    positions = [
        position_row(
            "7010",
            volume="1.0",
            entry="2026.01.01 10:00:00",
            exit="2026.01.01 12:00:00",
        ),
        position_row(
            "7011",
            volume="1.0",
            entry="2026.01.01 11:00:00",
            exit="2026.01.01 13:00:00",
        ),
    ]
    deals = [
        entry_deal("7010"),
        entry_deal("7011", time="2026.01.01 11:00:00"),
        close_deal("C1", time="2026.01.01 10:30:00", volume="0.5"),
        close_deal("C2", time="2026.01.01 11:30:00", volume="0.5"),
    ]
    draft = analyse(report_rows(positions, deals))
    assert draft.allocation.status == "ambiguous_global_allocation"
    assert draft.allocation.assignments_found == 2


def test_t55_numeric_inference_forbidden():
    positions = [position_row("7012", volume="0.5", profit="-5.0")]
    deals = [close_deal("C1", volume="1.0", profit="-5.0")]
    draft = analyse(report_rows(positions, deals))
    assert not draft.ok
    assert "volume_semantics_unvalidated" in codes(draft)
    trade = draft.trades[0]
    assert trade.volume_basis is VolumeBasis.UNKNOWN
    assert trade.volume is None
    assert trade.positions_volume_raw == Decimal("0.5")
    assert trade.raw_record["Volume"] == "0.5"
    assert draft.allocation.status == "not_attempted"


def test_t56_validated_outstanding_profile():
    positions = [position_row("7013", volume="0.25", profit="7.5")]
    deals = [close_deal("C1", volume="0.75", profit="7.5")]
    rows = report_rows(positions, deals)

    profile = VolumeProfile(
        profile_id="synthetic-outstanding-v1",
        positions_volume_semantics="outstanding",
        validated=True,
        validated_on="2026-01-01",
        parser_version="mt5-xlsx-p1",
    )
    validated = analyse(rows, volume_profile=profile)
    trade = validated.trades[0]
    assert trade.volume_basis is VolumeBasis.POSITIONS_REMAINING
    assert trade.closed_volume == Decimal("0.75")
    assert trade.volume == Decimal("1.00")
    assert trade.remaining_volume == Decimal("0.25")
    assert trade.writable

    unvalidated = analyse(rows)
    assert not unvalidated.ok
    assert "volume_semantics_unvalidated" in codes(unvalidated)


def test_t57_profile_contradiction_never_switches_reading():
    positions = [position_row("7014", volume="0.5", profit="10.0")]
    deals = [close_deal("C1", volume="1.0", profit="10.0")]
    profile = VolumeProfile(
        profile_id="synthetic-original-v1",
        positions_volume_semantics="original",
        validated=True,
    )
    draft = analyse(
        report_rows(positions, deals), volume_profile=profile
    )
    assert not draft.ok
    assert "volume_semantics_conflict" in codes(draft)
    assert draft.trades[0].volume_basis is VolumeBasis.POSITIONS_ORIGINAL
    assert all(not trade.writable for trade in draft.trades)


def test_t58_allocation_search_limit():
    positions = [
        position_row(f"80{i:02d}", volume="10.0") for i in range(60)
    ]
    deals = [entry_deal(f"80{i:02d}", volume="10.0") for i in range(60)]
    deals += [
        close_deal(f"L{i:02d}", time="2026.01.01 11:00:00", volume="0.1")
        for i in range(60)
    ]
    draft = analyse(report_rows(positions, deals), volume_profile=None)
    assert draft.allocation.status == "allocation_search_limit"
    assert "allocation_search_limit" in codes(draft)
    assert not draft.ok


def test_ambiguous_records_are_not_writable():
    positions = [position_row("7015"), position_row("7016")]
    deals = [
        entry_deal("7015"),
        entry_deal("7016"),
        close_deal("C1", volume="0.5"),
    ]
    draft = analyse(report_rows(positions, deals))
    assert draft.trades
    assert all(
        trade.reconciliation_state is ReconciliationState.AMBIGUOUS
        for trade in draft.trades
    )
    assert draft.trades_ready == ()
