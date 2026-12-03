"""Pre-trade risk validation.

The checker reports two distinct things:

* **violations** - breaches of limits configured on the account or plan;
* **warnings** - information that is missing or advisory.

Passing every check only means the proposal satisfies the rules recorded
in this journal. Nothing here places orders or connects to a broker.

Money math: without instrument metadata (contract size) and a conversion
rate to the account currency, a monetary risk amount cannot be computed,
so the checker reports ``None`` and a warning instead of guessing.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from trading_journal.models import Account, TradingPlan
from trading_journal.schemas.risk import (
    RiskCheckRequest,
    RiskCheckResponse,
    RiskIssue,
)
from trading_journal.services.account_service import AccountService
from trading_journal.services.analytics_service import AnalyticsService, Scope

ZERO = Decimal("0")
ONE_HUNDRED = Decimal("100")


def _issue(
    code: str,
    message: str,
    limit: Decimal | None = None,
    actual: Decimal | None = None,
) -> RiskIssue:
    return RiskIssue(code=code, message=message, limit=limit, actual=actual)


class RiskService:
    """Evaluate a proposed trade against configured limits."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.accounts = AccountService(session)
        self.analytics = AnalyticsService(session)

    def check(self, payload: RiskCheckRequest) -> RiskCheckResponse:
        """Run every configured check for a proposed trade."""
        account = self.accounts.get_model(payload.account_id)
        plan = self._resolve_plan(payload.plan_id)

        violations: list[RiskIssue] = []
        warnings: list[RiskIssue] = []

        # Reference balance: the account's configured initial balance.
        # Every percentage (risk per trade, daily limit, drawdown limit)
        # is expressed against it, so limits do not drift as results
        # accumulate. It is ``None`` when the account has no configured
        # starting balance - then percentage checks cannot run and the
        # response says so through a warning.
        reference = account.initial_balance

        # --- account state ------------------------------------------------
        if account.status == "breached":
            violations.append(
                _issue(
                    "ACCOUNT_BREACHED",
                    "This account is marked as breached; new risk should "
                    "not be taken.",
                )
            )
        elif account.status == "closed":
            violations.append(
                _issue(
                    "ACCOUNT_CLOSED",
                    "This account is closed; new trades are not allowed.",
                )
            )
        elif account.status == "paused":
            warnings.append(
                _issue("ACCOUNT_PAUSED", "This account is marked as paused.")
            )

        if plan is not None and not plan.is_active:
            warnings.append(
                _issue(
                    "PLAN_INACTIVE",
                    f"Trading plan {plan.name!r} is not active.",
                )
            )

        # --- risk amount ---------------------------------------------------
        risk_amount = self._risk_amount(payload, warnings)

        # --- risk percentage ----------------------------------------------
        risk_percentage: Decimal | None = None
        if risk_amount is not None:
            if reference is None or reference <= ZERO:
                warnings.append(
                    _issue(
                        "MISSING_REFERENCE_BALANCE",
                        "The account has no initial balance, so risk cannot "
                        "be expressed as a percentage.",
                    )
                )
            else:
                risk_percentage = (risk_amount / reference) * ONE_HUNDRED

                if (
                    plan is not None
                    and plan.risk_per_trade_limit is not None
                    and risk_percentage > plan.risk_per_trade_limit
                ):
                    violations.append(
                        _issue(
                            "RISK_PER_TRADE_LIMIT",
                            "Risk per trade exceeds the limit configured on "
                            "the trading plan.",
                            limit=plan.risk_per_trade_limit,
                            actual=risk_percentage,
                        )
                    )

        if payload.stop_loss is None:
            warnings.append(
                _issue(
                    "MISSING_STOP_LOSS",
                    "No stop loss was supplied, so monetary risk cannot be "
                    "verified.",
                )
            )
        if payload.take_profit is None:
            warnings.append(
                _issue(
                    "MISSING_TAKE_PROFIT",
                    "No take profit was supplied, so the reward-to-risk "
                    "ratio cannot be verified.",
                )
            )

        reward_risk = self._reward_risk(payload)

        # --- open positions ------------------------------------------------
        open_positions = self._open_positions(payload.account_id)
        aggregate_open_risk = self._aggregate_risk(
            open_positions, risk_amount, warnings
        )

        if (
            plan is not None
            and plan.max_simultaneous_positions is not None
            and len(open_positions) + 1 > plan.max_simultaneous_positions
        ):
            violations.append(
                _issue(
                    "MAX_SIMULTANEOUS_POSITIONS",
                    "Opening this trade would exceed the maximum number of "
                    "simultaneous positions allowed by the trading plan.",
                    limit=Decimal(plan.max_simultaneous_positions),
                    actual=Decimal(len(open_positions) + 1),
                )
            )

        # --- drawdown limits ----------------------------------------------
        daily_loss_limit_pct = (
            account.daily_drawdown_limit
            if account.daily_drawdown_limit is not None
            else plan.daily_loss_limit if plan is not None else None
        )
        daily_realized, daily_limit_amount = self._daily_loss(
            account, payload, daily_loss_limit_pct, reference
        )

        if (
            daily_limit_amount is not None
            and daily_realized is not None
            and -daily_realized >= daily_limit_amount
        ):
            violations.append(
                _issue(
                    "DAILY_DRAWDOWN_LIMIT",
                    "Today's realized loss has reached the configured "
                    "daily drawdown limit.",
                    limit=daily_limit_amount,
                    actual=abs(daily_realized),
                )
            )

        current_drawdown, current_drawdown_pct = self._current_drawdown(
            payload.account_id, reference
        )

        if (
            account.maximum_drawdown_limit is not None
            and current_drawdown_pct is not None
            and account.maximum_drawdown_limit > ZERO
            and current_drawdown_pct >= account.maximum_drawdown_limit
        ):
            violations.append(
                _issue(
                    "MAXIMUM_DRAWDOWN_LIMIT",
                    "Current drawdown has reached the configured maximum "
                    "drawdown limit.",
                    limit=account.maximum_drawdown_limit,
                    actual=current_drawdown_pct,
                )
            )

        if reference is None:
            warnings.append(
                _issue(
                    "MISSING_BALANCE",
                    "Account initial balance is unknown; percentage-based "
                    "limits could not all be evaluated.",
                )
            )

        return RiskCheckResponse(
            account_id=payload.account_id,
            passed=not violations,
            violations=violations,
            warnings=warnings,
            risk_amount=risk_amount,
            risk_percentage=risk_percentage,
            reward_risk_ratio=reward_risk,
            reference_balance=reference,
            account_status=account.status,
            open_positions=len(open_positions),
            aggregate_open_risk=aggregate_open_risk,
            daily_realized_loss=daily_realized,
            daily_loss_limit=daily_loss_limit_pct,
            current_drawdown=current_drawdown,
            current_drawdown_percentage=current_drawdown_pct,
            maximum_drawdown_limit=account.maximum_drawdown_limit,
        )

    # --- pieces ---------------------------------------------------------

    def _resolve_plan(self, plan_id: UUID | None) -> TradingPlan | None:
        if plan_id is None:
            return None
        plan = self.session.get(TradingPlan, str(plan_id))
        if plan is None:
            from trading_journal.core.errors import NotFoundError

            raise NotFoundError(f"Trading plan {plan_id} was not found.")
        return plan

    def _risk_amount(
        self,
        payload: RiskCheckRequest,
        warnings: list[RiskIssue],
    ) -> Decimal | None:
        """Monetary risk of the proposal, or ``None`` when not computable."""
        if payload.risk_amount is not None:
            return payload.risk_amount

        if payload.stop_loss is None:
            return None

        price_risk = abs(payload.entry_price - payload.stop_loss)
        if price_risk == ZERO:
            warnings.append(
                _issue(
                    "ZERO_RISK_DISTANCE",
                    "Entry price and stop loss are identical, so the stop "
                    "provides no protection.",
                )
            )
            return None

        if payload.contract_size is None:
            warnings.append(
                _issue(
                    "MISSING_CONTRACT_SIZE",
                    "contract_size is required to convert the stop distance "
                    "into money; supply it (or an explicit risk_amount).",
                )
            )
            return None

        quote_risk = price_risk * payload.position_size * payload.contract_size

        rate: Decimal | None
        if payload.same_quote_currency:
            rate = Decimal("1")
        else:
            rate = payload.quote_to_account_currency_rate

        if rate is None:
            warnings.append(
                _issue(
                    "MISSING_CONVERSION_RATE",
                    "quote_to_account_currency_rate is required unless the "
                    "instrument is quoted in the account currency "
                    "(same_quote_currency=true).",
                )
            )
            return None

        return quote_risk * rate

    @staticmethod
    def _reward_risk(payload: RiskCheckRequest) -> Decimal | None:
        if payload.stop_loss is None or payload.take_profit is None:
            return None
        risk = abs(payload.entry_price - payload.stop_loss)
        if risk == ZERO:
            return None
        return abs(payload.take_profit - payload.entry_price) / risk

    def _open_positions(self, account_id: UUID) -> list:
        from sqlalchemy import select

        from trading_journal.models import Trade

        return list(
            self.session.scalars(
                select(Trade).where(
                    Trade.account_id == str(account_id),
                    Trade.status == "open",
                )
            )
        )

    def _aggregate_risk(
        self,
        open_positions: list,
        new_risk: Decimal | None,
        warnings: list[RiskIssue],
    ) -> Decimal | None:
        """Total risk across open positions plus the proposal."""
        known = [
            trade.initial_risk_amount
            for trade in open_positions
            if trade.initial_risk_amount is not None
        ]

        if open_positions and len(known) < len(open_positions):
            warnings.append(
                _issue(
                    "INCOMPLETE_OPEN_RISK",
                    "Some open positions have no initial_risk_amount, so "
                    "aggregate risk is understated.",
                )
            )

        if not known and new_risk is None:
            return None

        aggregate = sum(known, ZERO)
        if new_risk is not None:
            aggregate += new_risk
        return aggregate

    def _daily_loss(
        self,
        account: Account,
        payload: RiskCheckRequest,
        limit_pct: Decimal | None,
        reference: Decimal | None,
    ) -> tuple[Decimal | None, Decimal | None]:
        """Realized P&L for the reference day and its monetary limit."""
        moment = payload.entry_time or datetime.now(timezone.utc)
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        day = moment.astimezone(timezone.utc).date()

        from sqlalchemy import select

        from trading_journal.models import Trade
        from trading_journal.utils.dates import ensure_utc

        rows = list(
            self.session.scalars(
                select(Trade).where(
                    Trade.account_id == str(account.account_id),
                    Trade.exit_time.isnot(None),
                )
            )
        )

        realized = sum(
            (
                trade.net_pnl
                for trade in rows
                if trade.net_pnl is not None
                and ensure_utc(trade.exit_time).date() == day  # type: ignore[arg-type]
            ),
            ZERO,
        )

        limit_amount: Decimal | None = None
        if limit_pct is not None and reference is not None and reference > ZERO:
            limit_amount = (reference * limit_pct) / ONE_HUNDRED

        return realized, limit_amount

    def _current_drawdown(
        self, account_id: UUID, reference: Decimal | None
    ) -> tuple[Decimal | None, Decimal | None]:
        """Current drawdown in money and as a share of the reference.

        The analytics drawdown endpoint reports the standard
        peak-equity percentage; risk limits are configured against the
        reference balance, so this uses that basis instead.
        """
        scope = Scope(account_id=account_id, start=None, end=None)
        report = self.analytics.drawdown(scope)
        amount = report.current_drawdown

        if reference is None or reference == ZERO:
            return amount, None
        return amount, (amount / reference) * ONE_HUNDRED
