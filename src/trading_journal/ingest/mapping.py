"""Canonical mapping: raw sections -> parsed value objects.

Alias tables are keyed **per section** (design section 0.2: the Deals
``Type`` column means buy/sell while the Positions ``Type`` column means
direction). Coercion itself lives only in ``coerce``.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from trading_journal.ingest.coerce import (
    normalize_text,
    parse_decimal,
    parse_optional_decimal,
    parse_timestamp,
)
from trading_journal.ingest.errors import IngestError
from trading_journal.ingest.models import (
    DealFlow,
    Direction,
    GridRow,
    ParsedDeal,
    ParsedPosition,
    RawSection,
)

POSITION_ALIASES: dict[str, frozenset[str]] = {
    "ticket": frozenset({"position", "positionid", "position_id", "ticket"}),
    "symbol": frozenset({"symbol", "instrument"}),
    "direction": frozenset({"type", "direction", "side"}),
    "volume": frozenset({"volume", "lots", "size"}),
    "sl": frozenset({"sl", "s/l", "stoploss", "stop_loss"}),
    "tp": frozenset({"tp", "t/p", "takeprofit", "take_profit"}),
    "commission": frozenset({"commission", "comm"}),
    "swap": frozenset({"swap", "swaps"}),
    "profit": frozenset({"profit", "p/l", "pnl"}),
}

DEAL_ALIASES: dict[str, frozenset[str]] = {
    "deal": frozenset({"deal", "dealid", "ticket"}),
    "symbol": frozenset({"symbol", "instrument"}),
    "type": frozenset({"type"}),
    "direction": frozenset({"direction", "dir"}),
    "volume": frozenset({"volume", "lots", "size"}),
    "price": frozenset({"price"}),
    "order": frozenset({"order", "orderid", "order_id"}),
    "position": frozenset(
        {"position", "positionid", "position_id", "positionticket"}
    ),
    "commission": frozenset({"commission", "comm"}),
    "fee": frozenset({"fee", "fees"}),
    "swap": frozenset({"swap", "swaps"}),
    "profit": frozenset({"profit", "p/l", "pnl"}),
    "balance": frozenset({"balance"}),
    "comment": frozenset({"comment", "comments"}),
}


def _normalize_header(value: Any) -> str:
    return "".join(
        character
        for character in normalize_text(value).lower()
        if character.isalnum()
    )


def _header_keys(header: Sequence[str]) -> list[str]:
    """Original header text, duplicate names suffixed ``__2``, ``__3``…"""
    counts: dict[str, int] = {}
    keys: list[str] = []
    for raw in header:
        text = normalize_text(raw)
        if not text:
            keys.append("")
            continue
        counts[text] = counts.get(text, 0) + 1
        suffix = "" if counts[text] == 1 else f"__{counts[text]}"
        keys.append(f"{text}{suffix}")
    return keys


def _raw_record(keys: Sequence[str], cells: Sequence[str]) -> dict[str, str]:
    record: dict[str, str] = {}
    for key, cell in zip(keys, cells):
        if key:
            record[key] = normalize_text(cell)
    return record


def _cell(cells: Sequence[str], index: int | None) -> str:
    if index is None or index >= len(cells):
        return ""
    return cells[index]


def _resolve(
    header: Sequence[str],
    aliases: Mapping[str, frozenset[str]],
) -> tuple[dict[str, int], list[int], list[int], list[str]]:
    """Resolve aliases plus the repeated ``Time``/``Price`` columns."""
    found: dict[str, int] = {}
    time_indices: list[int] = []
    price_indices: list[int] = []
    normalized = [_normalize_header(cell) for cell in header]

    for index, name in enumerate(normalized):
        if not name:
            continue
        if name == "time":
            time_indices.append(index)
            continue
        if name == "price":
            price_indices.append(index)
            continue
        for field, field_aliases in aliases.items():
            if name in field_aliases:
                if field in found:
                    raise IngestError(
                        "duplicate_column",
                        f"The header contains more than one column for "
                        f"{field!r}.",
                        details={"field": field, "columns": [found[field], index]},
                    )
                found[field] = index
                break

    return found, time_indices, price_indices, normalized


def map_positions(section: RawSection) -> list[ParsedPosition]:
    found, time_indices, price_indices, _ = _resolve(
        section.header, POSITION_ALIASES
    )

    missing = [
        field
        for field in ("ticket", "symbol", "direction", "volume", "profit")
        if field not in found
    ]
    if len(time_indices) < 2:
        missing.append("two Time columns (entry and exit)")
    if len(price_indices) < 2:
        missing.append("two Price columns (entry and exit)")
    if missing:
        raise IngestError(
            "missing_columns",
            "The Positions section is missing required columns: "
            + ", ".join(missing),
            source_row=section.header_row,
            details={"missing": missing},
        )

    keys = _header_keys(section.header)
    parsed: list[ParsedPosition] = []

    for row in section.rows:
        parsed.append(
            _map_position(
                row,
                keys,
                found,
                time_indices,
                price_indices,
            )
        )
    return parsed


def _map_position(
    row: GridRow,
    keys: Sequence[str],
    found: Mapping[str, int],
    time_indices: Sequence[int],
    price_indices: Sequence[int],
) -> ParsedPosition:
    cells = row.cells
    number = row.number

    ticket = normalize_text(_cell(cells, found["ticket"]))
    symbol = normalize_text(_cell(cells, found["symbol"])).upper()
    direction_text = normalize_text(_cell(cells, found["direction"])).lower()

    if not ticket:
        raise IngestError(
            "validation_error",
            f"Row {number}: Position identifier is empty.",
            source_row=number,
            details={"field": "position_ticket"},
        )
    if not symbol:
        raise IngestError(
            "validation_error",
            f"Row {number}: Symbol is empty.",
            source_row=number,
            details={"field": "symbol"},
        )

    if direction_text == "buy":
        direction = Direction.BUY
    elif direction_text == "sell":
        direction = Direction.SELL
    else:
        raise IngestError(
            "invalid_direction",
            f"Row {number}: unsupported direction {direction_text!r}; "
            "expected buy or sell.",
            source_row=number,
            details={"raw": direction_text},
        )

    entry_time, entry_basis = parse_timestamp(
        _cell(cells, time_indices[0]), field="entry_time", row=number
    )
    entry_price = parse_decimal(
        _cell(cells, price_indices[0]), field="entry_price", row=number
    )
    volume_raw = parse_decimal(
        _cell(cells, found["volume"]), field="volume", row=number
    )

    exit_time_raw = _cell(cells, time_indices[1])
    exit_price_raw = _cell(cells, price_indices[1])
    has_exit_time = normalize_text(exit_time_raw) != ""
    has_exit_price = normalize_text(exit_price_raw) != ""

    if has_exit_time != has_exit_price:
        raise IngestError(
            "validation_error",
            f"Row {number}: exit time and exit price must both be present "
            "or both be blank.",
            source_row=number,
            details={
                "exit_time": normalize_text(exit_time_raw),
                "exit_price": normalize_text(exit_price_raw),
            },
        )

    exit_time = None
    exit_basis = None
    exit_price = None
    if has_exit_time:
        exit_time, exit_basis = parse_timestamp(
            exit_time_raw, field="exit_time", row=number
        )
        exit_price = parse_decimal(
            exit_price_raw, field="exit_price", row=number
        )

    return ParsedPosition(
        source_row=number,
        ticket=ticket,
        symbol=symbol,
        direction=direction,
        volume_raw=volume_raw,
        entry_time=entry_time,
        entry_price=entry_price,
        stop_loss=parse_optional_decimal(
            _cell(cells, found.get("sl")), field="stop_loss", row=number
        ),
        take_profit=parse_optional_decimal(
            _cell(cells, found.get("tp")), field="take_profit", row=number
        ),
        exit_time=exit_time,
        exit_price=exit_price,
        commission=parse_optional_decimal(
            _cell(cells, found.get("commission")),
            field="commission",
            row=number,
        ),
        swap=parse_optional_decimal(
            _cell(cells, found.get("swap")), field="swap", row=number
        ),
        reported_profit=parse_optional_decimal(
            _cell(cells, found["profit"]),
            field="reported_profit",
            row=number,
        ),
        entry_time_basis=entry_basis,
        exit_time_basis=exit_basis,
        raw_record=_raw_record(keys, cells),
    )


def map_deals(section: RawSection) -> list[ParsedDeal]:
    found, time_indices, price_indices, _ = _resolve(
        section.header, DEAL_ALIASES
    )

    missing = [
        field
        for field in ("deal", "type", "direction", "volume")
        if field not in found
    ]
    if not time_indices:
        missing.append("Time column")
    if not price_indices:
        missing.append("Price column")
    if missing:
        raise IngestError(
            "missing_columns",
            "The Deals section is missing required columns: "
            + ", ".join(missing),
            source_row=section.header_row,
            details={"missing": missing},
        )

    keys = _header_keys(section.header)
    has_fee = "fee" in found
    parsed: list[ParsedDeal] = []

    for row in section.rows:
        parsed.append(
            _map_deal(
                row,
                keys,
                found,
                time_indices[0],
                price_indices[0],
                has_fee,
            )
        )
    return parsed


def _map_deal(
    row: GridRow,
    keys: Sequence[str],
    found: Mapping[str, int],
    time_index: int,
    price_index: int,
    has_fee: bool,
) -> ParsedDeal:
    cells = row.cells
    number = row.number

    deal_id = normalize_text(_cell(cells, found["deal"]))
    if not deal_id:
        raise IngestError(
            "validation_error",
            f"Row {number}: Deal identifier is empty.",
            source_row=number,
            details={"field": "deal_id"},
        )

    moment, basis = parse_timestamp(
        _cell(cells, time_index), field="deal_time", row=number
    )
    deal_type = normalize_text(_cell(cells, found["type"])).lower()
    flow_text = normalize_text(_cell(cells, found["direction"])).lower()
    flow: DealFlow | None
    if flow_text == "in":
        flow = DealFlow.IN
    elif flow_text == "out":
        flow = DealFlow.OUT
    else:
        flow = None

    return ParsedDeal(
        source_row=number,
        deal_id=deal_id,
        time=moment,
        symbol=normalize_text(_cell(cells, found.get("symbol"))).upper(),
        deal_type=deal_type,
        flow=flow,
        volume=parse_decimal(
            _cell(cells, found["volume"]), field="volume", row=number
        ),
        price=parse_optional_decimal(
            _cell(cells, price_index), field="price", row=number
        ),
        order_id=normalize_text(_cell(cells, found.get("order"))) or None,
        position_id=(
            normalize_text(_cell(cells, found.get("position"))) or None
        ),
        commission=parse_optional_decimal(
            _cell(cells, found.get("commission")),
            field="commission",
            row=number,
        ),
        fee=(
            parse_optional_decimal(
                _cell(cells, found.get("fee")), field="fee", row=number
            )
            if has_fee
            else None
        ),
        swap=parse_optional_decimal(
            _cell(cells, found.get("swap")), field="swap", row=number
        ),
        profit=parse_optional_decimal(
            _cell(cells, found.get("profit")), field="profit", row=number
        ),
        balance=parse_optional_decimal(
            _cell(cells, found.get("balance")), field="balance", row=number
        ),
        comment=normalize_text(_cell(cells, found.get("comment"))) or None,
        time_basis=basis,
        raw_record=_raw_record(keys, cells),
    )
