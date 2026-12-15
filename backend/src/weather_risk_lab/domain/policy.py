from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from re import fullmatch

from .weather import Location, WeatherTrigger


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            raise ValueError("Monetary amounts must use Decimal.")
        if not self.amount.is_finite() or self.amount < 0:
            raise ValueError("Monetary amounts must be finite and nonnegative.")
        if not isinstance(self.currency, str) or not fullmatch(
            "[A-Z]{3}", self.currency
        ):
            raise ValueError("Currency must be a three-letter uppercase code.")
        if self.currency == "GBP":
            _, digits, exponent = self.amount.as_tuple()
            if exponent < -2 and any(digits[exponent + 2 :]):
                raise ValueError("GBP amounts must be representable in whole pence.")


@dataclass(frozen=True)
class BinaryPayout:
    amount: Money

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Money) or self.amount.amount <= 0:
            raise ValueError("Binary payout amount must be positive Money.")

    def gross_amount(self, triggered: bool) -> Money:
        if type(triggered) is not bool:
            raise ValueError("Triggered must be a boolean.")
        return self.amount if triggered else Money(Decimal(0), self.amount.currency)


@dataclass(frozen=True)
class InsurancePolicy:
    location: Location
    trigger: WeatherTrigger
    payout: BinaryPayout
    annual_limit: Money
    coverage_start: date
    coverage_end: date

    def __post_init__(self) -> None:
        if not isinstance(self.location, Location):
            raise ValueError("Policy location must be a Location.")
        if not isinstance(self.trigger, WeatherTrigger):
            raise ValueError("Policy trigger must be a WeatherTrigger.")
        if not isinstance(self.payout, BinaryPayout):
            raise ValueError("Policy payout must be a BinaryPayout.")
        if not isinstance(self.annual_limit, Money) or self.annual_limit.amount <= 0:
            raise ValueError("Annual coverage limit must be positive Money.")
        if self.payout.amount.currency != self.annual_limit.currency:
            raise ValueError(
                "Payout and annual coverage limit must use the same currency."
            )
        if type(self.coverage_start) is not date or type(self.coverage_end) is not date:
            raise ValueError("Coverage boundaries must be local civil dates.")
        if self.coverage_start > self.coverage_end:
            raise ValueError("Coverage start must be on or before coverage end.")

    def covers(self, day: date) -> bool:
        if type(day) is not date:
            raise ValueError("Coverage can only be evaluated for a local civil date.")
        return self.coverage_start <= day <= self.coverage_end
