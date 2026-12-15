from dataclasses import dataclass
from datetime import date
from decimal import (
    MAX_EMAX,
    MAX_PREC,
    MIN_EMIN,
    ROUND_DOWN,
    Context,
    Decimal,
    Inexact,
    InvalidOperation,
)

from .policy import InsurancePolicy, Money
from .weather import WeatherObservation


@dataclass(frozen=True)
class AnnualCoverageState:
    """Amounts already paid by the caller for one policy and local calendar year."""

    year: int
    paid: Money

    def __post_init__(self) -> None:
        if (
            type(self.year) is not int
            or not date.min.year <= self.year <= date.max.year
        ):
            raise ValueError("Coverage year must be a valid calendar year.")
        if not isinstance(self.paid, Money):
            raise ValueError("Paid amount must be Money.")


@dataclass(frozen=True)
class DailyPayout:
    date: date
    triggered: bool
    gross_amount: Money
    payable_amount: Money

    def __post_init__(self) -> None:
        if type(self.date) is not date:
            raise ValueError("Payout date must be a local civil date.")
        if type(self.triggered) is not bool:
            raise ValueError("Triggered must be a boolean.")
        if not isinstance(self.gross_amount, Money) or not isinstance(
            self.payable_amount, Money
        ):
            raise ValueError("Gross and payable amounts must be Money.")
        if self.gross_amount.currency != self.payable_amount.currency:
            raise ValueError("Gross and payable amounts must use the same currency.")
        if self.payable_amount.amount > self.gross_amount.amount:
            raise ValueError("Payable amount must not exceed the gross amount.")
        if self.triggered != (self.gross_amount.amount > 0):
            raise ValueError("Gross amount must be positive exactly when triggered.")


def _without_trailing_zeros(amount: Decimal) -> Decimal:
    sign, digits, exponent = amount.as_tuple()
    end = len(digits)
    while end > 1 and not digits[end - 1]:
        end -= 1
    if end == len(digits):
        return amount
    return Decimal((sign, digits[:end], exponent + len(digits) - end))


def _cap_payout(gross: Decimal, limit: Decimal, paid: Decimal) -> Decimal:
    if not gross or paid == limit:
        return Decimal(0)
    if not paid:
        return min(gross, limit)

    # A lower bound can prove that the full gross payout fits.
    gross_digits = len(_without_trailing_zeros(gross).as_tuple().digits)
    context = Context(
        prec=max(28, gross_digits),
        rounding=ROUND_DOWN,
        Emin=MIN_EMIN,
        Emax=MAX_EMAX,
        clamp=0,
        flags=[],
        traps=[InvalidOperation],
    )
    lower_bound = context.subtract(limit, paid)
    if lower_bound >= gross:
        return gross
    if not context.flags[Inexact]:
        return lower_bound

    # The lower bound did not settle the cap, so compute the exact remainder.
    limit = _without_trailing_zeros(limit)
    paid = _without_trailing_zeros(paid)
    exponent = min(limit.as_tuple().exponent, paid.as_tuple().exponent)
    precision = max(limit.adjusted(), MIN_EMIN) - exponent + 1
    if precision > MAX_PREC:
        raise ValueError("Remaining coverage exceeds supported Decimal precision.")
    context.prec = precision
    context.traps[Inexact] = True
    return min(gross, context.subtract(limit, paid))


def calculate_payout(
    policy: InsurancePolicy,
    observation: WeatherObservation | None,
    coverage: AnnualCoverageState,
) -> DailyPayout:
    """Evaluate one civil date using the policy's caller-supplied annual coverage."""
    if not isinstance(policy, InsurancePolicy):
        raise ValueError("An insurance policy is required.")
    if not isinstance(observation, WeatherObservation):
        raise ValueError("A valid weather observation is required.")
    if not isinstance(coverage, AnnualCoverageState):
        raise ValueError("Annual coverage state is required.")
    if observation.location != policy.location:
        raise ValueError("Observation location must match the policy location.")
    if not policy.covers(observation.date):
        raise ValueError("Observation date falls outside the policy coverage period.")
    if coverage.year != observation.date.year:
        raise ValueError(
            "Coverage year must match the observation's local calendar year."
        )

    limit = policy.annual_limit
    paid = coverage.paid
    if paid.currency != limit.currency:
        raise ValueError("Paid amount must use the policy currency.")
    if paid.amount > limit.amount:
        raise ValueError("Paid amount must not exceed the annual coverage limit.")

    triggered = policy.trigger.is_satisfied_by(observation)
    gross = policy.payout.gross_amount(triggered)
    payable = _cap_payout(gross.amount, limit.amount, paid.amount)
    return DailyPayout(
        observation.date, triggered, gross, Money(payable, limit.currency)
    )
