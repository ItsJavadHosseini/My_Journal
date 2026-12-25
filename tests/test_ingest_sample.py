"""Golden-set tests against the two real MT5 reports (T01-T11, T15, T43, T46).

The numbers are literals from the approved design (section 0.2) so a future
change cannot quietly re-baseline them. No database is opened.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest

from trading_journal.ingest import (
    Direction,
    ProfitConvention,
    TimeBasis,
    VolumeBasis,
    analyse_path,
)

DATA = Path(__file__).resolve().parents[1] / "test_data"
HTML = DATA / "ReportHistory-14202697.html"
XLSX = DATA / "ReportHistory-14202697.xlsx"
ACCOUNT = UUID("00000000-0000-0000-0000-000000000001")

BLANK_TP_TICKETS = {
    "266824433",
    "270317901",
    "270363141",
    "272989277",
    "272989770",
    "275038418",
}

PARITY_FIELDS = (
    "position_ticket",
    "symbol",
    "direction",
    "volume",
    "closed_volume",
    "remaining_volume",
    "entry_time",
    "entry_price",
    "stop_loss",
    "take_profit",
    "exit_time",
    "exit_price",
    "status",
    "reported_profit",
    "gross_pnl",
    "commission",
    "swap",
    "other_fees",
    "net_pnl",
    "volume_basis",
    "profit_convention",
    "close_count",
)


@pytest.fixture(scope="module")
def html_draft():
    return analyse_path(HTML, ACCOUNT)


@pytest.fixture(scope="module")
def xlsx_draft():
    return analyse_path(XLSX, ACCOUNT)


def total(trades, field):
    return sum((getattr(trade, field) or Decimal("0")) for trade in trades)


def test_t01_html_positions(html_draft):
    trades = html_draft.trades
    assert len(trades) == 36
    assert total(trades, "reported_profit") == Decimal("-160.23")
    assert total(trades, "commission") == Decimal("-42.16")
    assert total(trades, "swap") == Decimal("0.00")


def test_t02_xlsx_positions(xlsx_draft):
    trades = xlsx_draft.trades
    assert len(trades) == 36
    assert total(trades, "reported_profit") == Decimal("-160.23")
    assert total(trades, "commission") == Decimal("-42.16")


def test_t03_format_parity(html_draft, xlsx_draft):
    assert len(html_draft.trades) == len(xlsx_draft.trades)
    for left, right in zip(html_draft.trades, xlsx_draft.trades):
        assert {
            field: getattr(left, field) for field in PARITY_FIELDS
        } == {
            field: getattr(right, field) for field in PARITY_FIELDS
        }


def test_t04_hidden_cells(html_draft):
    assert html_draft.counts["hidden_cells"] == 110
    first = html_draft.trades[0]
    assert first.position_ticket == "265860329"
    assert first.symbol == "XAUUSD"


def test_t05_blank_optional_values(html_draft, xlsx_draft):
    for draft in (html_draft, xlsx_draft):
        blank = {
            trade.position_ticket
            for trade in draft.trades
            if trade.take_profit is None
        }
        assert blank == BLANK_TP_TICKETS
        assert all(trade.stop_loss is not None for trade in draft.trades)


def test_t06_section_boundaries(html_draft, xlsx_draft):
    for draft in (html_draft, xlsx_draft):
        assert draft.counts["positions_read"] == 36
        assert draft.counts["orders_read"] == 72
        assert draft.counts["deals_read"] == 73


def test_t07_deposit_excluded(html_draft, xlsx_draft):
    for draft in (html_draft, xlsx_draft):
        assert len(draft.excluded_cash_flows) == 1
        flow = draft.excluded_cash_flows[0]
        assert flow.deal_id == "246936968"
        assert flow.deal_type == "charge"
        assert flow.amount == Decimal("6000.00")
        assert flow.comment == "Initial+Deposit"
        assert all(
            trade.position_ticket != "246936968" for trade in draft.trades
        )


def test_t08_reconciliation_identities(html_draft, xlsx_draft):
    for draft in (html_draft, xlsx_draft):
        assert draft.ok
        assert draft.checks
        assert all(draft.checks.values()), draft.checks
        assert draft.reconciliation_status == "ok"
        assert draft.allocation.status == "ok"
        assert draft.allocation.assignments_found == 1


def test_t09_profit_convention(html_draft, xlsx_draft):
    for draft in (html_draft, xlsx_draft):
        assert {
            trade.profit_convention for trade in draft.trades
        } == {ProfitConvention.GROSS_EX_COSTS}


def test_t10_rounding_tolerance(html_draft, xlsx_draft):
    assert total(html_draft.trades, "net_pnl") == Decimal("-202.39")
    assert total(xlsx_draft.trades, "net_pnl") == Decimal("-202.39")
    assert total(html_draft.trades, "net_pnl") == total(
        xlsx_draft.trades, "net_pnl"
    )


def test_t11_encoding(html_draft):
    assert html_draft.file.encoding == "utf-16"
    assert html_draft.file.format == "mt5_html"
    assert html_draft.report_account_login == "14202697"
    assert html_draft.report_account_meta["currency"] == "USD"


def test_t15_wall_clock_timestamps(html_draft):
    expected = datetime(2026, 9, 7, 18, 12, 53)
    assert html_draft.trades[0].entry_time == expected
    assert html_draft.trades[0].entry_time.tzinfo is None
    assert all(
        trade.entry_time_basis is TimeBasis.BROKER_LOCAL_UNCONFIRMED
        for trade in html_draft.trades
    )


def test_t43_three_pnl_concepts(html_draft):
    for trade in html_draft.trades:
        assert trade.reported_profit == trade.gross_pnl
        assert trade.net_pnl == (
            trade.reported_profit + trade.commission + trade.swap
            + trade.other_fees
        )
    assert total(html_draft.trades, "reported_profit") == Decimal("-160.23")
    assert total(html_draft.trades, "gross_pnl") == Decimal("-160.23")
    assert total(html_draft.trades, "net_pnl") == Decimal("-202.39")


def test_t46_volume_conservation(html_draft, xlsx_draft):
    for draft in (html_draft, xlsx_draft):
        assert draft.checks["R9.8"] is True
        assert draft.checks["R9.9"] is True
        assert total(draft.trades, "volume") == Decimal("8.41")
        assert total(draft.trades, "closed_volume") == Decimal("8.41")
        assert all(
            trade.volume_basis is VolumeBasis.ENTRY_DEAL
            for trade in draft.trades
        )
        assert all(trade.remaining_volume == 0 for trade in draft.trades)
        assert all(trade.close_count == 1 for trade in draft.trades)


def test_provenance_is_captured(html_draft):
    trade = html_draft.trades[0]
    assert trade.source_format == "mt5_html"
    assert trade.source_file_name == HTML.name
    assert len(trade.source_file_sha256) == 64
    assert trade.source_section == "positions"
    assert trade.source_row > 0
    assert trade.raw_record["Volume"] == "0.05"
    assert trade.positions_volume_raw == Decimal("0.05")
    assert trade.entry_deal_id is not None
    assert len(trade.closing_deal_ids) == 1


def test_direction_counts(html_draft):
    buys = sum(
        1 for trade in html_draft.trades if trade.direction is Direction.BUY
    )
    assert buys == 17
