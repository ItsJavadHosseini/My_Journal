"""Immutable value objects for the P1 ingest pipeline.

Design Revision 19, sections 2, 3 and 6. Parsers produce raw cell grids;
``structure`` slices them into sections; ``mapping`` builds the parsed
records; ``reconcile`` produces ``CanonicalTrade`` values.

Nothing here imports SQLAlchemy, FastAPI or the ORM.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Mapping
from uuid import UUID


# ---------------------------------------------------------------------------
# Enumerations (the canonical vocabulary of the design)
# ---------------------------------------------------------------------------


class Direction(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class Status(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


class DealFlow(StrEnum):
    """The Deals ``Direction`` column: into or out of a position."""

    IN = "in"
    OUT = "out"


class VolumeBasis(StrEnum):
    ENTRY_DEAL = "entry_deal"
    POSITIONS_ORIGINAL = "positions_original"
    POSITIONS_REMAINING = "positions_remaining"
    UNKNOWN = "unknown"


class ProfitConvention(StrEnum):
    GROSS_EX_COSTS = "gross_ex_costs"
    NET_INCLUSIVE = "net_inclusive"
    UNKNOWN = "unknown"


class ReconciliationState(StrEnum):
    MATCHED = "matched"
    UNMATCHED = "unmatched"
    AMBIGUOUS = "ambiguous"
    NO_DEALS = "no_deals"
    NO_RESULTS = "no_results"


class TimeBasis(StrEnum):
    BROKER_LOCAL_UNCONFIRMED = "broker_local_unconfirmed"
    BROKER_TZ_KNOWN = "broker_tz_known"
    UTC_EXPLICIT = "utc_explicit"


# ---------------------------------------------------------------------------
# Raw input
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class GridRow:
    """One materialised source row.

    ``number`` is the 1-based row in the delivered file (HTML ``<tr>``
    index, XLSX worksheet row). ``cells`` are visible cells only.
    """

    number: int
    cells: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RawGrid:
    rows: tuple[GridRow, ...]
    hidden_cells: int = 0


@dataclass(frozen=True, slots=True)
class FileInfo:
    name: str
    sha256: str
    size: int
    format: str
    encoding: str | None = None


@dataclass(frozen=True, slots=True)
class RawSection:
    name: str
    title_row: int
    header_row: int
    header: tuple[str, ...]
    rows: tuple[GridRow, ...]


@dataclass(frozen=True, slots=True)
class ParsedReport:
    """A report sliced into sections with report-level metadata."""

    file: FileInfo
    generated_at: datetime | None
    account_login: str | None
    account_meta: Mapping[str, str]
    positions: RawSection
    deals: RawSection | None
    results: Mapping[str, str]
    balance: Mapping[str, str]
    orders_count: int


# ---------------------------------------------------------------------------
# Parsed (still raw-valued) records
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ParsedPosition:
    """One Positions row, with source values coerced but not interpreted."""

    source_row: int
    ticket: str
    symbol: str
    direction: Direction
    volume_raw: Decimal
    entry_time: datetime
    entry_price: Decimal
    stop_loss: Decimal | None
    take_profit: Decimal | None
    exit_time: datetime | None
    exit_price: Decimal | None
    commission: Decimal | None
    swap: Decimal | None
    reported_profit: Decimal | None
    entry_time_basis: TimeBasis
    exit_time_basis: TimeBasis | None
    raw_record: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class ParsedDeal:
    """One Deals row. ``direction`` is the in/out column, not buy/sell."""

    source_row: int
    deal_id: str
    time: datetime
    symbol: str
    deal_type: str
    flow: DealFlow | None
    volume: Decimal
    price: Decimal | None
    order_id: str | None
    position_id: str | None
    commission: Decimal | None
    fee: Decimal | None
    swap: Decimal | None
    profit: Decimal | None
    balance: Decimal | None
    comment: str | None
    time_basis: TimeBasis
    raw_record: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class ParsedResults:
    total_net_profit: Decimal | None = None
    gross_profit: Decimal | None = None
    gross_loss: Decimal | None = None
    profit_factor: Decimal | None = None
    expected_payoff: Decimal | None = None
    total_trades: int | None = None
    short_trades: int | None = None
    long_trades: int | None = None
    profit_trades: int | None = None
    loss_trades: int | None = None
    largest_profit_trade: Decimal | None = None
    largest_loss_trade: Decimal | None = None
    average_profit_trade: Decimal | None = None
    average_loss_trade: Decimal | None = None
    max_consecutive_wins: int | None = None
    max_consecutive_losses: int | None = None
    raw: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ParsedBalance:
    balance: Decimal | None = None
    credit: Decimal | None = None
    floating_pl: Decimal | None = None
    equity: Decimal | None = None
    margin: Decimal | None = None
    free_margin: Decimal | None = None
    margin_level: Decimal | None = None


# ---------------------------------------------------------------------------
# Volume semantics (Q13)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class VolumeProfile:
    """A declarative, validated statement about Positions ``Volume``.

    A profile is only usable when ``validated`` is true. Its semantics are
    never inferred from comparing numbers (Q13).
    """

    profile_id: str
    positions_volume_semantics: str
    validated: bool = False
    validated_on: str | None = None
    parser_version: str = ""

    def __post_init__(self) -> None:
        if self.positions_volume_semantics not in {"original", "outstanding"}:
            raise ValueError(
                "positions_volume_semantics must be 'original' or "
                "'outstanding'."
            )
        if not self.profile_id:
            raise ValueError("profile_id must be a non-empty string.")

    @property
    def basis(self) -> VolumeBasis:
        if self.positions_volume_semantics == "original":
            return VolumeBasis.POSITIONS_ORIGINAL
        return VolumeBasis.POSITIONS_REMAINING

    def as_source_data(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "positions_volume_semantics": self.positions_volume_semantics,
            "validated": self.validated,
            "validated_on": self.validated_on,
            "parser_version": self.parser_version,
        }


# ---------------------------------------------------------------------------
# Issues and evidence
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Issue:
    code: str
    severity: str
    message: str
    rule: str = ""
    source_row: int | None = None
    details: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ExcludedCashFlow:
    deal_id: str
    deal_type: str
    amount: Decimal
    comment: str | None = None
    source_row: int | None = None


@dataclass(frozen=True, slots=True)
class AllocationSummary:
    """Outcome of R2's whole-report allocation.

    ``status`` is ``ok`` when exactly one complete assignment exists,
    otherwise ``ambiguous_global_allocation``, ``no_valid_allocation``,
    ``allocation_search_limit``, ``partial_close_unbalanced`` or
    ``not_attempted``.
    """

    status: str = "not_attempted"
    method: Mapping[str, str] = field(default_factory=dict)
    assignments: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    assignments_found: int = 0
    contested: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    solutions: tuple[Mapping[str, str], ...] = ()
    candidate_edges: int = 0
    nodes_explored: int = 0


# ---------------------------------------------------------------------------
# Canonical output
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CanonicalTrade:
    """The single object that crosses from parsing into persistence.

    Field meanings are those of Revision 19 section 3.2. ``volume`` is
    ``None`` only for a blocked record whose original volume could not be
    established; such a record is never writable.
    """

    account_id: UUID
    position_ticket: str
    symbol: str
    direction: Direction
    volume: Decimal | None
    closed_volume: Decimal | None
    remaining_volume: Decimal | None
    entry_time: datetime
    entry_price: Decimal
    stop_loss: Decimal | None
    take_profit: Decimal | None
    exit_time: datetime | None
    exit_price: Decimal | None
    status: Status
    reported_profit: Decimal | None
    gross_pnl: Decimal | None
    commission: Decimal | None
    swap: Decimal | None
    other_fees: Decimal | None
    net_pnl: Decimal | None
    profit_convention: ProfitConvention
    reconciliation_state: ReconciliationState
    volume_basis: VolumeBasis
    entry_time_basis: TimeBasis
    exit_time_basis: TimeBasis | None
    entry_deal_id: str | None
    closing_deal_ids: tuple[str, ...]
    close_count: int
    exit_price_vwap: Decimal | None
    positions_volume_raw: Decimal | None
    volume_profile: Mapping[str, Any] | None
    source_format: str
    source_file_name: str
    source_file_sha256: str
    source_section: str
    source_row: int
    parser_version: str
    report_generated_at: datetime | None
    report_account_login: str | None
    report_account_meta: Mapping[str, str]
    raw_record: Mapping[str, str]
    warnings: tuple[str, ...] = ()

    @property
    def writable(self) -> bool:
        """A trade is writable only with a volume and no blocked state."""
        return (
            self.volume is not None
            and self.reconciliation_state is not ReconciliationState.AMBIGUOUS
        )


@dataclass(frozen=True, slots=True)
class ImportDraft:
    """The immutable result of ``analyse_*``. Never touches a database."""

    file: FileInfo
    report_generated_at: datetime | None
    report_account_login: str | None
    report_account_meta: Mapping[str, str]
    results: ParsedResults | None
    balance: ParsedBalance | None
    trades: tuple[CanonicalTrade, ...]
    issues: tuple[Issue, ...]
    excluded_cash_flows: tuple[ExcludedCashFlow, ...]
    allocation: AllocationSummary
    reconciliation_status: str
    counts: Mapping[str, int]
    checks: Mapping[str, bool]

    @property
    def blocking_errors(self) -> tuple[Issue, ...]:
        return tuple(i for i in self.issues if i.severity == "blocking")

    @property
    def warnings(self) -> tuple[Issue, ...]:
        return tuple(i for i in self.issues if i.severity == "warning")

    @property
    def ok(self) -> bool:
        """True when nothing blocks a future commit."""
        return not self.blocking_errors

    @property
    def trades_ready(self) -> tuple[CanonicalTrade, ...]:
        """Trades a commit could write; empty while anything blocks the run."""
        if not self.ok:
            return ()
        return tuple(t for t in self.trades if t.writable)
