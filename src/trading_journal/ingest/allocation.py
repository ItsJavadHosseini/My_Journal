"""R2: closing-deal allocation with whole-report uniqueness (Q14).

A1 (broker position id) and A2 (order link) are fixed constraints. A3 is
accepted only when **exactly one** complete assignment of the remaining
``out`` deals to positions satisfies the symbol/direction/window rules and
volume conservation. Enumeration order never decides anything: the search
counts solutions over the whole assignment space and stops at two.

This module is pure; it knows nothing about the database.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Mapping, Sequence

from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.models import (
    AllocationSummary,
    DealFlow,
    Direction,
    Issue,
    ParsedDeal,
)

MAX_CANDIDATE_EDGES = 2_000
MAX_NODES_EXPLORED = 50_000


@dataclass(frozen=True, slots=True)
class AllocationPosition:
    """The subset of a position that participates in allocation."""

    ticket: str
    symbol: str
    direction: Direction
    entry_time: datetime
    exit_time: datetime | None
    capacity: Decimal | None


@dataclass(frozen=True, slots=True)
class AllocationOutcome:
    summary: AllocationSummary
    issues: tuple[Issue, ...]


def _expected_deal_type(direction: Direction) -> str:
    return "sell" if direction is Direction.BUY else "buy"


def _fits_window(position: AllocationPosition, deal: ParsedDeal) -> bool:
    if deal.time < position.entry_time:
        return False
    if position.exit_time is not None and deal.time > position.exit_time:
        return False
    return True


def _is_candidate(position: AllocationPosition, deal: ParsedDeal) -> bool:
    return (
        position.symbol == deal.symbol
        and deal.deal_type == _expected_deal_type(position.direction)
        and _fits_window(position, deal)
    )


def allocate(
    out_deals: Sequence[ParsedDeal],
    positions: Sequence[AllocationPosition],
    *,
    max_candidate_edges: int = MAX_CANDIDATE_EDGES,
    max_nodes: int = MAX_NODES_EXPLORED,
) -> AllocationOutcome:
    issues: list[Issue] = []
    by_ticket = {position.ticket: position for position in positions}
    fixed: dict[str, list[ParsedDeal]] = {
        position.ticket: [] for position in positions
    }
    remaining: list[ParsedDeal] = []
    seen_deals: set[str] = set()
    unresolved: list[ParsedDeal] = []

    for deal in out_deals:
        if deal.deal_id in seen_deals:
            raise IngestError(
                "duplicate_in_file",
                f"Deal {deal.deal_id} appears more than once.",
                source_row=deal.source_row,
            )
        seen_deals.add(deal.deal_id)

        if deal.position_id:
            target = by_ticket.get(deal.position_id)
            if target is None:
                issues.append(
                    Issue(
                        code="unclassified_deal",
                        severity="blocking",
                        message=(
                            f"Deal {deal.deal_id} names position "
                            f"{deal.position_id}, which is not in the file."
                        ),
                        rule="R2.A1",
                        source_row=deal.source_row,
                        details={
                            "deal_id": deal.deal_id,
                            "position_id": deal.position_id,
                        },
                    )
                )
                unresolved.append(deal)
                continue
            if target.symbol != deal.symbol:
                issues.append(
                    Issue(
                        code="allocation_check_mismatch",
                        severity="warning",
                        message=(
                            f"Deal {deal.deal_id} is linked to position "
                            f"{target.ticket} but its symbol differs; the "
                            "identifier wins."
                        ),
                        rule="R2.A1",
                        source_row=deal.source_row,
                        details={
                            "deal_id": deal.deal_id,
                            "position_symbol": target.symbol,
                            "deal_symbol": deal.symbol,
                        },
                    )
                )
            fixed[target.ticket].append(deal)
            continue

        linked = by_ticket.get(deal.order_id) if deal.order_id else None
        if linked is not None and linked.symbol == deal.symbol:
            fixed[linked.ticket].append(deal)
            continue

        remaining.append(deal)

    if unresolved:
        return AllocationOutcome(
            summary=AllocationSummary(
                status="no_valid_allocation",
                contested={
                    deal.deal_id: (deal.position_id or "")
                    for deal in unresolved
                },
            ),
            issues=tuple(issues),
        )

    residual: dict[str, Decimal | None] = {}
    for position in positions:
        if position.capacity is None:
            residual[position.ticket] = None
            continue
        used = sum(
            (deal.volume for deal in fixed[position.ticket]), Decimal("0")
        )
        residual[position.ticket] = position.capacity - used

    over_capacity = [
        ticket for ticket, value in residual.items() if value is not None
        and value < 0
    ]
    if over_capacity:
        assignments = _fixed_assignments(fixed)
        return AllocationOutcome(
            summary=AllocationSummary(
                status="partial_close_unbalanced",
                assignments=assignments,
                method=_methods(fixed, assignments),
                assignments_found=1,
            ),
            issues=tuple(issues),
        )

    volumes = {deal.deal_id: deal.volume for deal in remaining}
    candidates, edges = _build_candidates(remaining, positions, residual)
    if edges > max_candidate_edges:
        return AllocationOutcome(
            summary=AllocationSummary(
                status="allocation_search_limit",
                candidate_edges=edges,
            ),
            issues=tuple(issues),
        )

    no_candidate = [
        deal for deal in remaining if not candidates.get(deal.deal_id)
    ]

    if not no_candidate:
        solutions, nodes, limited = _enumerate(
            candidates, residual, volumes, max_nodes
        )
        if limited:
            return AllocationOutcome(
                summary=AllocationSummary(
                    status="allocation_search_limit",
                    candidate_edges=edges,
                    nodes_explored=nodes,
                ),
                issues=tuple(issues),
            )
        if solutions:
            if len(solutions) > 1:
                return AllocationOutcome(
                    summary=_ambiguous(candidates, solutions, edges, nodes),
                    issues=tuple(issues),
                )
            return AllocationOutcome(
                summary=_accepted(fixed, solutions[0], edges, nodes),
                issues=tuple(issues),
            )

    # No assignment satisfies volume conservation. Re-check without the
    # capacity filter so a single, uniquely-shaped but over-consuming
    # allocation can be reported as partial_close_unbalanced (T25) instead
    # of a vague no_valid_allocation.
    relaxed_candidates, relaxed_edges = _build_candidates(
        remaining, positions, None
    )
    if relaxed_edges > max_candidate_edges:
        return AllocationOutcome(
            summary=AllocationSummary(
                status="allocation_search_limit",
                candidate_edges=relaxed_edges,
            ),
            issues=tuple(issues),
        )

    relaxed, nodes, limited = _enumerate(
        relaxed_candidates, None, volumes, max_nodes
    )
    if limited:
        return AllocationOutcome(
            summary=AllocationSummary(
                status="allocation_search_limit",
                candidate_edges=relaxed_edges,
                nodes_explored=nodes,
            ),
            issues=tuple(issues),
        )
    if len(relaxed) > 1:
        return AllocationOutcome(
            summary=_ambiguous(
                relaxed_candidates, relaxed, relaxed_edges, nodes
            ),
            issues=tuple(issues),
        )
    if len(relaxed) == 1:
        assignments = _merge(fixed, relaxed[0])
        return AllocationOutcome(
            summary=AllocationSummary(
                status="partial_close_unbalanced",
                assignments=assignments,
                method=_methods(fixed, assignments),
                assignments_found=1,
                candidate_edges=edges,
                nodes_explored=nodes,
            ),
            issues=tuple(issues),
        )

    contested = {
        deal.deal_id: tuple(
            position.ticket
            for position in positions
            if _is_candidate(position, deal)
        )
        for deal in remaining
    }
    issues.append(
        Issue(
            code="no_valid_allocation",
            severity="blocking",
            message=(
                "No complete assignment of closing deals to positions "
                "satisfies the symbol, direction, lifetime and volume rules."
            ),
            rule="R2.A3",
            details={"contested": _json_contested(contested)},
        )
    )
    return AllocationOutcome(
        summary=AllocationSummary(
            status="no_valid_allocation",
            contested=contested,
            candidate_edges=edges,
            nodes_explored=nodes,
        ),
        issues=tuple(issues),
    )


def _build_candidates(
    deals: Sequence[ParsedDeal],
    positions: Sequence[AllocationPosition],
    residual: Mapping[str, Decimal | None] | None,
) -> tuple[dict[str, tuple[str, ...]], int]:
    candidates: dict[str, tuple[str, ...]] = {}
    edges = 0
    for deal in deals:
        options: list[str] = []
        for position in positions:
            if not _is_candidate(position, deal):
                continue
            if residual is not None:
                available = residual.get(position.ticket)
                if available is not None and deal.volume > available:
                    continue
            options.append(position.ticket)
        candidates[deal.deal_id] = tuple(options)
        edges += len(options)
    return candidates, edges


def _enumerate(
    candidates: Mapping[str, tuple[str, ...]],
    residual: Mapping[str, Decimal | None] | None,
    volumes: Mapping[str, Decimal],
    max_nodes: int,
) -> tuple[list[dict[str, str]], int, bool]:
    """Enumerate complete assignments, stopping after two solutions."""
    deal_ids = sorted(
        candidates, key=lambda deal_id: (len(candidates[deal_id]), deal_id)
    )
    solutions: list[dict[str, str]] = []
    nodes = 0
    limited = False
    chosen: dict[str, str] = {}
    remaining = dict(residual) if residual is not None else None

    def walk(index: int) -> None:
        nonlocal nodes, limited
        if limited or len(solutions) >= 2:
            return
        nodes += 1
        if nodes > max_nodes:
            limited = True
            return
        if index == len(deal_ids):
            solutions.append(dict(chosen))
            return

        deal_id = deal_ids[index]
        options = candidates[deal_id]
        if not options:
            return

        amount = volumes[deal_id]
        for ticket in options:
            consumed = False
            if remaining is not None:
                capacity = remaining.get(ticket)
                if capacity is not None:
                    if amount > capacity:
                        continue
                    remaining[ticket] = capacity - amount
                    consumed = True
            chosen[deal_id] = ticket
            walk(index + 1)
            del chosen[deal_id]
            if consumed and remaining is not None:
                remaining[ticket] = remaining[ticket] + amount  # type: ignore[operator]
            if limited or len(solutions) >= 2:
                return

    walk(0)
    return solutions, nodes, limited


def _fixed_assignments(
    fixed: Mapping[str, Sequence[ParsedDeal]],
) -> dict[str, tuple[str, ...]]:
    return {
        ticket: tuple(deal.deal_id for deal in deals)
        for ticket, deals in fixed.items()
        if deals
    }


def _merge(
    fixed: Mapping[str, Sequence[ParsedDeal]],
    solution: Mapping[str, str],
) -> dict[str, tuple[str, ...]]:
    merged: dict[str, list[str]] = {}
    for ticket, deals in fixed.items():
        if deals:
            merged.setdefault(ticket, []).extend(
                deal.deal_id for deal in deals
            )
    for deal_id, ticket in solution.items():
        merged.setdefault(ticket, []).append(deal_id)
    return {
        ticket: tuple(sorted(deal_ids))
        for ticket, deal_ids in sorted(merged.items())
    }


def _methods(
    fixed: Mapping[str, Sequence[ParsedDeal]],
    assignments: Mapping[str, tuple[str, ...]],
) -> dict[str, str]:
    methods: dict[str, str] = {}
    for ticket, deal_ids in assignments.items():
        fixed_ids = {deal.deal_id for deal in fixed.get(ticket, ())}
        if any(deal_id not in fixed_ids for deal_id in deal_ids):
            methods[ticket] = "A3"
        elif fixed.get(ticket):
            methods[ticket] = "A1" if fixed[ticket][0].position_id else "A2"
        else:
            methods[ticket] = "A3"
    return methods


def _accepted(
    fixed: Mapping[str, Sequence[ParsedDeal]],
    solution: Mapping[str, str],
    edges: int,
    nodes: int,
) -> AllocationSummary:
    assignments = _merge(fixed, solution)
    return AllocationSummary(
        status="ok",
        assignments=assignments,
        method=_methods(fixed, assignments),
        assignments_found=1,
        solutions=(dict(solution),),
        candidate_edges=edges,
        nodes_explored=nodes,
    )


def _ambiguous(
    candidates: Mapping[str, tuple[str, ...]],
    solutions: Sequence[Mapping[str, str]],
    edges: int,
    nodes: int,
) -> AllocationSummary:
    contested = {
        deal_id: options
        for deal_id, options in candidates.items()
        if len(options) > 1
    }
    return AllocationSummary(
        status="ambiguous_global_allocation",
        assignments_found=len(solutions),
        contested=contested,
        solutions=tuple(dict(solution) for solution in solutions),
        candidate_edges=edges,
        nodes_explored=nodes,
    )


def _json_contested(
    contested: Mapping[str, tuple[str, ...]],
) -> list[dict[str, object]]:
    return [
        {"deal_id": deal_id, "candidate_position_tickets": list(tickets)}
        for deal_id, tickets in sorted(contested.items())
    ]
