"""Financial reconciliation (design section 6, R1-R9, V1-V7).

Positions produce the trades; Deals and Results decide whether they may be
committed. Volume semantics come only from a complete entry-deal total or
a validated parser profile (Q13) — never from a numeric comparison.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping, Sequence
from uuid import UUID

from trading_journal.ingest.allocation import (
    AllocationPosition,
    allocate,
)
from trading_journal.ingest.coerce import decimal_text
from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.models import (
    AllocationSummary,
    CanonicalTrade,
    DealFlow,
    Direction,
    ExcludedCashFlow,
    Issue,
    ParsedBalance,
    ParsedDeal,
    ParsedPosition,
    ParsedReport,
    ParsedResults,
    ProfitConvention,
    ReconciliationState,
    Status,
    TimeBasis,
    VolumeBasis,
    VolumeProfile,
)

PARSER_VERSIONS = {
    "mt5_html": "mt5-html-p1",
    "mt5_xlsx": "mt5-xlsx-p1",
}

_TOLERANCES = {
    "mt5_xlsx": Decimal("0.00"),
    "mt5_html": Decimal("0.01"),
}


@dataclass(frozen=True, slots=True)
class ReconcileOutcome:
    trades: tuple[CanonicalTrade, ...]
    issues: tuple[Issue, ...]
    excluded_cash_flows: tuple[ExcludedCashFlow, ...]
    allocation: AllocationSummary
    checks: Mapping[str, bool]
    reconciliation_status: str


@dataclass
class _PositionCosts:
    commission: Decimal | None = None
    swap: Decimal | None = None
    other_fees: Decimal | None = None


def reconcile(
    report: ParsedReport,
    positions: Sequence[ParsedPosition],
    deals: Sequence[ParsedDeal] | None,
    *,
    account_id: UUID,
    volume_profile: VolumeProfile | None,
    profit_convention_override: str | None = None,
) -> ReconcileOutcome:
    issues: list[Issue] = []
    checks: dict[str, bool] = {}
    tolerance = _TOLERANCES.get(report.file.format, Decimal("0.00"))

    trade_deals, cash_flows = _classify_deals(deals or (), issues)
    entry_deals: dict[str, list[ParsedDeal]] = defaultdict(list)
    all_entry_deals: list[ParsedDeal] = []
    ticket_set = {position.ticket for position in positions}

    for deal in trade_deals:
        if deal.flow is not DealFlow.IN:
            continue
        all_entry_deals.append(deal)
        if deal.order_id and deal.order_id in ticket_set:
            entry_deals[deal.order_id].append(deal)
        else:
            issues.append(
                Issue(
                    code="unlinked_entry_deal",
                    severity="warning",
                    message=(
                        f"Entry deal {deal.deal_id} is not linked to a "
                        "position by its Order column."
                    ),
                    rule="R1",
                    source_row=deal.source_row,
                    details={"deal_id": deal.deal_id},
                )
            )

    basis, volumes, used_profile = _volume_semantics(
        positions, entry_deals, volume_profile, issues
    )

    out_deals = [d for d in trade_deals if d.flow is DealFlow.OUT]
    has_deals_section = deals is not None

    unknown_volume = [
        position
        for position in positions
        if basis[position.ticket] is VolumeBasis.UNKNOWN
    ]

    allocation = AllocationSummary()
    assignments: Mapping[str, tuple[str, ...]] = {}
    closed: dict[str, Decimal | None] = {
        position.ticket: None for position in positions
    }
    closing_by_ticket: dict[str, list[ParsedDeal]] = defaultdict(list)

    if unknown_volume:
        allocation = AllocationSummary(status="not_attempted")
    elif has_deals_section:
        alloc_positions = [
            AllocationPosition(
                ticket=position.ticket,
                symbol=position.symbol,
                direction=position.direction,
                entry_time=position.entry_time,
                exit_time=position.exit_time,
                capacity=volumes[position.ticket]
                if basis[position.ticket]
                in (VolumeBasis.ENTRY_DEAL, VolumeBasis.POSITIONS_ORIGINAL)
                else None,
            )
            for position in positions
        ]
        outcome = allocate(out_deals, alloc_positions)
        allocation = outcome.summary
        issues.extend(outcome.issues)
        assignments = allocation.assignments
        closed = _closed_volumes(positions, assignments, out_deals)
        closing_by_ticket = _closing_deals(assignments, out_deals)

        if allocation.status == "partial_close_unbalanced":
            issues.extend(
                _volume_violation_issues(
                    positions, basis, closed, used_profile
                )
            )
        elif allocation.status != "ok":
            issues.append(_allocation_issue(allocation))
    else:
        allocation = AllocationSummary(status="not_attempted")

    # Volume semantics that depend on the observed closed volume. A failed
    # allocation already reported its own, more specific issue.
    for position in positions if allocation.status == "ok" else ():
        if basis[position.ticket] is VolumeBasis.UNKNOWN:
            continue
        closed_value = closed.get(position.ticket)
        if closed_value is None:
            continue
        if (
            basis[position.ticket] is VolumeBasis.POSITIONS_ORIGINAL
            and position.volume_raw < closed_value
        ):
            issues.append(_profile_conflict(position, "original", closed_value))
        if (
            basis[position.ticket] is VolumeBasis.POSITIONS_REMAINING
            and position.volume_raw > closed_value
        ):
            issues.append(_profile_conflict(position, "outstanding", closed_value))

    for position in unknown_volume:
        issues.append(
            Issue(
                code="volume_semantics_unvalidated",
                severity="blocking",
                message=(
                    f"Position {position.ticket}: original volume cannot be "
                    "established from a complete entry-deal total and no "
                    "validated volume profile applies. Refusing to guess."
                ),
                rule="R6",
                source_row=position.source_row,
                details={
                    "position_ticket": position.ticket,
                    "positions_volume_raw": decimal_text(position.volume_raw),
                },
            )
        )

    # An 'outstanding' profile needs an observed closed volume to reconstruct
    # the original one; without a Deals section that volume does not exist.
    unestablished: set[str] = set()
    if not has_deals_section:
        for position in positions:
            if (
                basis[position.ticket] is VolumeBasis.POSITIONS_REMAINING
                and closed.get(position.ticket) is None
            ):
                unestablished.add(position.ticket)
                issues.append(
                    Issue(
                        code="volume_semantics_unvalidated",
                        severity="blocking",
                        message=(
                            f"Position {position.ticket}: an 'outstanding' "
                            "profile cannot establish the original volume "
                            "without a Deals section. Refusing to guess."
                        ),
                        rule="R6",
                        source_row=position.source_row,
                        details={
                            "position_ticket": position.ticket,
                            "positions_volume_raw": decimal_text(
                                position.volume_raw
                            ),
                            "reason": "outstanding_profile_without_deals",
                        },
                    )
                )

    costs = {
        position.ticket: _position_costs(
            position,
            entry_deals[position.ticket],
            closing_by_ticket[position.ticket],
        )
        for position in positions
    }

    results = _parse_results(report, issues)
    convention = _detect_convention(
        positions,
        costs,
        results,
        profit_convention_override,
        tolerance,
        issues,
    )

    reported_total = _sum(
        position.reported_profit
        for position in positions
        if position.reported_profit is not None
    )
    costs_total = _costs_total(costs, positions)

    trades = [
        _build_trade(
            report=report,
            account_id=account_id,
            position=position,
            basis=basis[position.ticket],
            volume=volumes[position.ticket],
            closed=closed.get(position.ticket),
            closing=closing_by_ticket[position.ticket],
            entry_deals=entry_deals[position.ticket],
            costs=costs[position.ticket],
            convention=convention,
            results=results,
            has_deals_section=has_deals_section,
            allocation_blocked=allocation.status
            not in ("ok", "not_attempted")
            or position.ticket in unestablished,
            profile=used_profile.get(position.ticket),
            issues=issues,
        )
        for position in positions
    ]

    _run_report_checks(
        checks=checks,
        issues=issues,
        report=report,
        positions=positions,
        trades=trades,
        cash_flows=cash_flows,
        results=results,
        all_deals=deals or (),
        total_net=results.total_net_profit if results else None,
        reported_total=reported_total,
        costs_total=costs_total,
        tolerance=tolerance,
        entry_deals=all_entry_deals,
        closed=closed,
        out_deals=out_deals,
        allocation=allocation,
    )

    blocking = any(issue.severity == "blocking" for issue in issues)
    warning = any(issue.severity == "warning" for issue in issues)
    status = "failed" if blocking else ("warning" if warning else "ok")

    return ReconcileOutcome(
        trades=tuple(trades),
        issues=tuple(issues),
        excluded_cash_flows=tuple(cash_flows),
        allocation=allocation,
        checks=checks,
        reconciliation_status=status,
    )


def _classify_deals(
    deals: Sequence[ParsedDeal],
    issues: list[Issue],
) -> tuple[list[ParsedDeal], list[ExcludedCashFlow]]:
    trade_deals: list[ParsedDeal] = []
    cash_flows: list[ExcludedCashFlow] = []

    for deal in deals:
        if deal.deal_type not in {"buy", "sell"}:
            if deal.symbol:
                raise IngestError(
                    "unknown_transaction_type",
                    f"Deal {deal.deal_id} has type {deal.deal_type!r} and a "
                    "symbol; it is neither a trade nor a cash flow.",
                    source_row=deal.source_row,
                    details={"deal_id": deal.deal_id},
                )
            if deal.flow is DealFlow.OUT:
                raise IngestError(
                    "unknown_transaction_type",
                    f"Deal {deal.deal_id} has a non-trade type in the 'out' "
                    "direction.",
                    source_row=deal.source_row,
                    details={"deal_id": deal.deal_id},
                )
            cash_flows.append(
                ExcludedCashFlow(
                    deal_id=deal.deal_id,
                    deal_type=deal.deal_type,
                    amount=deal.profit or Decimal("0"),
                    comment=deal.comment,
                    source_row=deal.source_row,
                )
            )
            continue

        if not deal.symbol:
            raise IngestError(
                "unclassified_deal",
                f"Deal {deal.deal_id} has trade type {deal.deal_type!r} but "
                "no symbol.",
                source_row=deal.source_row,
                details={"deal_id": deal.deal_id},
            )
        if deal.flow is None:
            raise IngestError(
                "unknown_transaction_type",
                f"Deal {deal.deal_id} has no in/out direction.",
                source_row=deal.source_row,
                details={"deal_id": deal.deal_id},
            )
        trade_deals.append(deal)

    if cash_flows:
        issues.append(
            Issue(
                code="cash_flow_excluded",
                severity="info",
                message=(
                    f"{len(cash_flows)} non-trade cash flow(s) excluded from "
                    "trades and net P&L."
                ),
                rule="R7",
                details={
                    "deal_ids": [flow.deal_id for flow in cash_flows],
                },
            )
        )
    return trade_deals, cash_flows


def _volume_semantics(
    positions: Sequence[ParsedPosition],
    entry_deals: Mapping[str, Sequence[ParsedDeal]],
    profile: VolumeProfile | None,
    issues: list[Issue],
) -> tuple[
    dict[str, VolumeBasis],
    dict[str, Decimal | None],
    dict[str, Mapping[str, Any] | None],
]:
    basis: dict[str, VolumeBasis] = {}
    volumes: dict[str, Decimal | None] = {}
    used_profile: dict[str, Mapping[str, Any] | None] = {}

    for position in positions:
        entries = entry_deals.get(position.ticket, ())
        volume: Decimal | None = None
        if entries and all(deal.volume > 0 for deal in entries):
            basis[position.ticket] = VolumeBasis.ENTRY_DEAL
            volume = _sum(deal.volume for deal in entries)
        elif profile is not None and profile.validated:
            basis[position.ticket] = profile.basis
            if profile.basis is VolumeBasis.POSITIONS_ORIGINAL:
                volume = position.volume_raw
            used_profile[position.ticket] = profile.as_source_data()
        else:
            basis[position.ticket] = VolumeBasis.UNKNOWN
            volume = None

        volumes[position.ticket] = volume

        for deal in entries:
            if deal.price is not None and deal.price != position.entry_price:
                issues.append(
                    Issue(
                        code="entry_deal_mismatch",
                        severity="warning",
                        message=(
                            f"Position {position.ticket}: entry deal price "
                            f"{decimal_text(deal.price)} differs from the "
                            f"Positions price {decimal_text(position.entry_price)}."
                            " The Positions row wins."
                        ),
                        rule="R1",
                        source_row=position.source_row,
                        details={
                            "deal_id": deal.deal_id,
                            "deal_price": decimal_text(deal.price),
                            "position_price": decimal_text(
                                position.entry_price
                            ),
                        },
                    )
                )
            if deal.time != position.entry_time:
                issues.append(
                    Issue(
                        code="entry_deal_time_mismatch",
                        severity="warning",
                        message=(
                            f"Position {position.ticket}: entry deal time "
                            f"{deal.time.isoformat(sep=' ')} differs from the "
                            f"Positions time "
                            f"{position.entry_time.isoformat(sep=' ')}. "
                            "The Positions row wins."
                        ),
                        rule="R1",
                        source_row=position.source_row,
                        details={
                            "deal_id": deal.deal_id,
                            "deal_time": deal.time.isoformat(sep=" "),
                            "position_time": position.entry_time.isoformat(
                                sep=" "
                            ),
                        },
                    )
                )

    return basis, volumes, used_profile


def _closed_volumes(
    positions: Sequence[ParsedPosition],
    assignments: Mapping[str, tuple[str, ...]],
    out_deals: Sequence[ParsedDeal],
) -> dict[str, Decimal | None]:
    by_id = {deal.deal_id: deal for deal in out_deals}
    closed: dict[str, Decimal | None] = {}
    for position in positions:
        deal_ids = assignments.get(position.ticket, ())
        closed[position.ticket] = _sum(
            by_id[deal_id].volume for deal_id in deal_ids if deal_id in by_id
        )
    return closed


def _closing_deals(
    assignments: Mapping[str, tuple[str, ...]],
    out_deals: Sequence[ParsedDeal],
) -> dict[str, list[ParsedDeal]]:
    by_id = {deal.deal_id: deal for deal in out_deals}
    closing: dict[str, list[ParsedDeal]] = defaultdict(list)
    for ticket, deal_ids in assignments.items():
        closing[ticket] = sorted(
            (by_id[deal_id] for deal_id in deal_ids if deal_id in by_id),
            key=lambda deal: (deal.time, deal.deal_id),
        )
    return closing


def _allocation_issue(allocation: AllocationSummary) -> Issue:
    if allocation.status == "ambiguous_global_allocation":
        message = (
            "More than one complete assignment of closing deals to "
            "positions satisfies the rules. Refusing to choose."
        )
        rule = "R2.A3/Q14"
    elif allocation.status == "allocation_search_limit":
        message = (
            "The allocation search exceeded its bound; no first solution "
            "was accepted."
        )
        rule = "R2"
    else:
        message = (
            "No complete assignment of closing deals to positions is valid."
        )
        rule = "R2"
    return Issue(
        code=allocation.status,
        severity="blocking",
        message=message,
        rule=rule,
        details={
            "assignments_found": allocation.assignments_found,
            "contested": [
                {
                    "deal_id": deal_id,
                    "candidate_position_tickets": list(tickets),
                }
                for deal_id, tickets in sorted(allocation.contested.items())
            ],
            "solutions": [
                dict(solution) for solution in allocation.solutions
            ],
            "candidate_edges": allocation.candidate_edges,
            "nodes_explored": allocation.nodes_explored,
        },
    )


def _volume_violation_issues(
    positions: Sequence[ParsedPosition],
    basis: Mapping[str, VolumeBasis],
    closed: Mapping[str, Decimal | None],
    used_profile: Mapping[str, Mapping[str, Any] | None],
) -> list[Issue]:
    issues: list[Issue] = []
    for position in positions:
        closed_value = closed.get(position.ticket)
        if closed_value is None:
            continue
        profile = used_profile.get(position.ticket)
        if (
            basis[position.ticket] is VolumeBasis.POSITIONS_ORIGINAL
            and position.volume_raw < closed_value
        ):
            issues.append(
                _profile_conflict(position, "original", closed_value)
            )
        elif (
            basis[position.ticket] is VolumeBasis.POSITIONS_REMAINING
            and position.volume_raw > closed_value
        ):
            issues.append(
                _profile_conflict(position, "outstanding", closed_value)
            )
        else:
            issues.append(
                Issue(
                    code="partial_close_unbalanced",
                    severity="blocking",
                    message=(
                        f"Position {position.ticket}: allocated closing "
                        f"volume {decimal_text(closed_value)} exceeds its "
                        f"original volume "
                        f"{decimal_text(position.volume_raw)}."
                    ),
                    rule="V4",
                    source_row=position.source_row,
                    details={
                        "position_ticket": position.ticket,
                        "closed_volume": decimal_text(closed_value),
                        "positions_volume_raw": decimal_text(
                            position.volume_raw
                        ),
                        "volume_profile": profile,
                    },
                )
            )
    return issues


def _profile_conflict(
    position: ParsedPosition,
    semantics: str,
    closed_value: Decimal,
) -> Issue:
    return Issue(
        code="volume_semantics_conflict",
        severity="blocking",
        message=(
            f"Position {position.ticket}: Positions Volume "
            f"{decimal_text(position.volume_raw)} contradicts the validated "
            f"'{semantics}' profile against allocated closing volume "
            f"{decimal_text(closed_value)}. The reading is not switched."
        ),
        rule="V7/R6",
        source_row=position.source_row,
        details={
            "position_ticket": position.ticket,
            "positions_volume_raw": decimal_text(position.volume_raw),
            "closed_volume": decimal_text(closed_value),
            "profile_semantics": semantics,
        },
    )


def _position_costs(
    position: ParsedPosition,
    entries: Sequence[ParsedDeal],
    closing: Sequence[ParsedDeal],
) -> _PositionCosts:
    related = list(entries) + list(closing)

    if related and all(deal.commission is not None for deal in related):
        commission = _sum(deal.commission for deal in related)
    else:
        commission = position.commission

    if position.swap is not None:
        swap = position.swap
    elif related and all(deal.swap is not None for deal in related):
        swap = _sum(deal.swap for deal in related)
    else:
        swap = None

    if related and all(deal.fee is not None for deal in related):
        other_fees = _sum(deal.fee for deal in related)
    else:
        other_fees = None

    return _PositionCosts(
        commission=commission, swap=swap, other_fees=other_fees
    )


def _parse_results(
    report: ParsedReport,
    issues: list[Issue],
) -> ParsedResults | None:
    from trading_journal.ingest.structure import parse_results

    results = parse_results(report)
    if results is None:
        issues.append(
            Issue(
                code="results_missing",
                severity="warning",
                message=(
                    "The report has no Results block; the profit convention "
                    "cannot be detected."
                ),
                rule="R9",
            )
        )
    return results


def _detect_convention(
    positions: Sequence[ParsedPosition],
    costs: Mapping[str, _PositionCosts],
    results: ParsedResults | None,
    override: str | None,
    tolerance: Decimal,
    issues: list[Issue],
) -> ProfitConvention:
    if override is not None:
        try:
            return ProfitConvention(override)
        except ValueError as exc:
            raise IngestError(
                "validation_error",
                f"Unknown profit convention {override!r}.",
                details={"allowed": [c.value for c in ProfitConvention]},
            ) from exc

    if results is None or results.total_net_profit is None:
        return ProfitConvention.UNKNOWN

    reported = _sum(
        position.reported_profit
        for position in positions
        if position.reported_profit is not None
    )
    costs_total = _costs_total(costs, positions)
    total_net = results.total_net_profit

    if abs(reported - total_net) <= tolerance:
        return ProfitConvention.NET_INCLUSIVE
    if abs(reported + costs_total - total_net) <= tolerance:
        return ProfitConvention.GROSS_EX_COSTS

    issues.append(
        Issue(
            code="reconciliation_failed",
            severity="blocking",
            message=(
                "The report's Total Net Profit matches neither the reported "
                "position profit nor that profit plus costs; the profit "
                "convention is unknown."
            ),
            rule="R9.4",
            details={
                "reason": "profit_convention_unknown",
                "reported_profit": decimal_text(reported),
                "costs": decimal_text(costs_total),
                "total_net_profit": decimal_text(total_net),
            },
        )
    )
    return ProfitConvention.UNKNOWN


def _costs_total(
    costs: Mapping[str, _PositionCosts],
    positions: Sequence[ParsedPosition],
) -> Decimal:
    total = Decimal("0")
    for position in positions:
        item = costs[position.ticket]
        total += item.commission or Decimal("0")
        total += item.swap or Decimal("0")
        total += item.other_fees or Decimal("0")
    return total


def _build_trade(
    *,
    report: ParsedReport,
    account_id: UUID,
    position: ParsedPosition,
    basis: VolumeBasis,
    volume: Decimal | None,
    closed: Decimal | None,
    closing: Sequence[ParsedDeal],
    entry_deals: Sequence[ParsedDeal],
    costs: _PositionCosts,
    convention: ProfitConvention,
    results: ParsedResults | None,
    has_deals_section: bool,
    allocation_blocked: bool,
    profile: Mapping[str, Any] | None,
    issues: list[Issue],
) -> CanonicalTrade:
    blocked = basis is VolumeBasis.UNKNOWN or allocation_blocked
    remaining: Decimal | None = None

    if closed is not None:
        if basis is VolumeBasis.POSITIONS_REMAINING:
            volume = closed + position.volume_raw
            remaining = position.volume_raw
        elif volume is not None:
            remaining = volume - closed
            if remaining < 0:
                remaining = None

    costs_known = (
        costs.commission is not None
        and costs.swap is not None
        and costs.other_fees is not None
    )
    total_costs = (
        (costs.commission or Decimal("0"))
        + (costs.swap or Decimal("0"))
        + (costs.other_fees or Decimal("0"))
    )

    gross: Decimal | None = None
    net: Decimal | None = None

    if convention is ProfitConvention.GROSS_EX_COSTS:
        gross = position.reported_profit
        if gross is None and closing:
            gross = _sum(deal.profit for deal in closing)
        if gross is not None and costs_known:
            net = gross + total_costs
    elif convention is ProfitConvention.NET_INCLUSIVE:
        net = position.reported_profit
        if net is not None and costs_known:
            gross = net - total_costs

    if remaining is not None and position.exit_time is not None:
        status = Status.CLOSED if remaining == 0 else Status.OPEN
    elif closed is None and position.exit_time is not None:
        status = Status.CLOSED
    else:
        status = Status.OPEN

    if blocked:
        state = ReconciliationState.AMBIGUOUS
    elif not has_deals_section:
        state = ReconciliationState.NO_DEALS
    elif position.exit_time is not None and not closing:
        state = ReconciliationState.UNMATCHED
        issues.append(
            Issue(
                code="unmatched_position",
                severity="warning",
                message=(
                    f"Position {position.ticket} has exit data but no closing "
                    "deal was allocated to it."
                ),
                rule="R2",
                source_row=position.source_row,
                details={"position_ticket": position.ticket},
            )
        )
    elif results is None:
        state = ReconciliationState.NO_RESULTS
    else:
        state = ReconciliationState.MATCHED

    exit_time = position.exit_time
    if closing:
        exit_time = max(deal.time for deal in closing)

    exit_price_vwap = None
    if closing:
        total_volume = _sum(deal.volume for deal in closing)
        if total_volume > 0 and all(
            deal.price is not None for deal in closing
        ):
            exit_price_vwap = (
                _sum(
                    (deal.price or Decimal("0")) * deal.volume
                    for deal in closing
                )
                / total_volume
            )

    warnings = tuple(
        issue.code
        for issue in issues
        if issue.source_row == position.source_row
        and issue.severity == "warning"
    )

    return CanonicalTrade(
        account_id=account_id,
        position_ticket=position.ticket,
        symbol=position.symbol,
        direction=position.direction,
        volume=volume,
        closed_volume=closed,
        remaining_volume=remaining,
        entry_time=position.entry_time,
        entry_price=position.entry_price,
        stop_loss=position.stop_loss,
        take_profit=position.take_profit,
        exit_time=exit_time,
        exit_price=position.exit_price,
        status=status,
        reported_profit=position.reported_profit,
        gross_pnl=gross,
        commission=costs.commission,
        swap=costs.swap,
        other_fees=costs.other_fees,
        net_pnl=net,
        profit_convention=convention,
        reconciliation_state=state,
        volume_basis=basis,
        entry_time_basis=position.entry_time_basis,
        exit_time_basis=position.exit_time_basis,
        entry_deal_id=entry_deals[0].deal_id if entry_deals else None,
        closing_deal_ids=tuple(deal.deal_id for deal in closing),
        close_count=len(closing),
        exit_price_vwap=exit_price_vwap,
        positions_volume_raw=position.volume_raw,
        volume_profile=profile,
        source_format=report.file.format,
        source_file_name=report.file.name,
        source_file_sha256=report.file.sha256,
        source_section="positions",
        source_row=position.source_row,
        parser_version=PARSER_VERSIONS.get(report.file.format, "p1"),
        report_generated_at=report.generated_at,
        report_account_login=report.account_login,
        report_account_meta=dict(report.account_meta),
        raw_record=dict(position.raw_record),
        warnings=warnings,
    )


def _run_report_checks(
    *,
    checks: dict[str, bool],
    issues: list[Issue],
    report: ParsedReport,
    positions: Sequence[ParsedPosition],
    trades: Sequence[CanonicalTrade],
    cash_flows: Sequence[ExcludedCashFlow],
    results: ParsedResults | None,
    all_deals: Sequence[ParsedDeal],
    total_net: Decimal | None,
    reported_total: Decimal,
    costs_total: Decimal,
    tolerance: Decimal,
    entry_deals: Sequence[ParsedDeal],
    closed: Mapping[str, Decimal | None],
    out_deals: Sequence[ParsedDeal],
    allocation: AllocationSummary,
) -> None:
    if report.deals is None:
        return

    closing_profit = _sum(
        deal.profit
        for deal in all_deals
        if deal.flow is DealFlow.OUT and deal.profit is not None
    )
    deal_commission = _sum(
        deal.commission
        for deal in all_deals
        if deal.commission is not None
    )
    deal_profit = _sum(
        deal.profit for deal in all_deals if deal.profit is not None
    )
    cash_total = _sum(flow.amount for flow in cash_flows)

    _check(
        checks,
        issues,
        "R9.1",
        reported_total,
        closing_profit,
        tolerance,
        "warning",
        "The sum of Positions Profit differs from the sum of closing-deal "
        "profit.",
    )
    _check(
        checks,
        issues,
        "R9.2",
        _sum(
            trade.commission
            for trade in trades
            if trade.commission is not None
        ),
        deal_commission,
        tolerance,
        "warning",
        "The sum of position commissions differs from the sum of deal "
        "commissions.",
    )
    _check(
        checks,
        issues,
        "R9.3",
        deal_profit - cash_total,
        reported_total,
        tolerance,
        "warning",
        "Deals profit minus excluded cash flows differs from Positions "
        "profit.",
    )
    if results is not None and total_net is not None:
        _check(
            checks,
            issues,
            "R9.4",
            reported_total + costs_total,
            total_net,
            tolerance,
            "blocking",
            "Reported profit plus costs differs from Results Total Net Profit.",
        )

    if results is not None:
        if results.total_trades is not None:
            _check(
                checks,
                issues,
                "R9.5",
                Decimal(len(positions)),
                Decimal(results.total_trades),
                Decimal("0"),
                "blocking",
                "Results Total Trades differs from the number of positions.",
            )
        if results.short_trades is not None:
            _check(
                checks,
                issues,
                "R9.6a",
                Decimal(
                    sum(
                        1
                        for position in positions
                        if position.direction is Direction.SELL
                    )
                ),
                Decimal(results.short_trades),
                Decimal("0"),
                "blocking",
                "Results short-trade count differs from the file.",
            )
        if results.long_trades is not None:
            _check(
                checks,
                issues,
                "R9.6b",
                Decimal(
                    sum(
                        1
                        for position in positions
                        if position.direction is Direction.BUY
                    )
                ),
                Decimal(results.long_trades),
                Decimal("0"),
                "blocking",
                "Results long-trade count differs from the file.",
            )

    balance = _parse_balance_or_none(report)
    if (
        balance is not None
        and balance.balance is not None
        and total_net is not None
    ):
        _check(
            checks,
            issues,
            "R9.7",
            balance.balance,
            cash_total + total_net,
            tolerance,
            "warning",
            "The reported balance differs from deposits plus Total Net Profit.",
        )

    if positions and all(
        any(deal.order_id == position.ticket for deal in entry_deals)
        for position in positions
    ):
        _check(
            checks,
            issues,
            "R9.8",
            _sum(
                trade.volume
                for trade in trades
                if trade.volume is not None
            ),
            _sum(deal.volume for deal in entry_deals),
            Decimal("0"),
            "warning",
            "The sum of canonical volumes differs from entry-deal volume.",
        )

    if allocation.status == "ok":
        _check(
            checks,
            issues,
            "R9.9",
            _sum(
                value
                for value in closed.values()
                if value is not None
            ),
            _sum(deal.volume for deal in out_deals),
            Decimal("0"),
            "blocking",
            "Allocated closing volume differs from the volume of out deals.",
        )


def _check(
    checks: dict[str, bool],
    issues: list[Issue],
    name: str,
    actual: Decimal,
    expected: Decimal,
    tolerance: Decimal,
    severity: str,
    message: str,
) -> None:
    passed = abs(actual - expected) <= tolerance
    checks[name] = passed
    if passed:
        return
    issues.append(
        Issue(
            code="reconciliation_failed",
            severity=severity,
            message=message,
            rule=name,
            details={
                "check": name,
                "actual": decimal_text(actual),
                "expected": decimal_text(expected),
                "delta": decimal_text(actual - expected),
                "tolerance": decimal_text(tolerance),
            },
        )
    )


def _parse_balance_or_none(report: ParsedReport) -> ParsedBalance | None:
    from trading_journal.ingest.structure import parse_balance

    return parse_balance(report)


def _sum(values: Any) -> Decimal:
    total = Decimal("0")
    for value in values:
        if value is not None:
            total += value
    return total
