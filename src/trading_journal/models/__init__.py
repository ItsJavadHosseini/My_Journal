"""ORM models for the API layer.

Importing this module registers every table on the declarative metadata,
which Alembic needs in order to configure ``target_metadata``.
"""

from trading_journal.db.base import Base
from trading_journal.models.account import (
    ACCOUNT_STATUSES,
    ACCOUNT_TYPES,
    Account,
    AccountSnapshot,
)
from trading_journal.models.trade import (
    TAG_KINDS,
    TRADE_DIRECTIONS,
    TRADE_STATUSES,
    JournalEntry,
    Tag,
    Trade,
    TradingPlan,
    trade_tags,
)

__all__ = [
    "ACCOUNT_STATUSES",
    "ACCOUNT_TYPES",
    "TAG_KINDS",
    "TRADE_DIRECTIONS",
    "TRADE_STATUSES",
    "Account",
    "AccountSnapshot",
    "Base",
    "JournalEntry",
    "Tag",
    "Trade",
    "TradingPlan",
    "trade_tags",
]
