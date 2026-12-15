from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from weather_risk_lab.domain.policy import BinaryPayout, InsurancePolicy, Money


@pytest.mark.parametrize(
    "amount",
    [
        -1,
        10000.0,
        "10000.00",
        Decimal("-0.01"),
        Decimal("NaN"),
        Decimal("sNaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        Decimal("0.001"),
        Decimal("10.00100"),
    ],
)
def test_rejects_invalid_gbp_amounts(amount: object) -> None:
    with pytest.raises(ValueError, match="Monetary amounts|GBP amounts"):
        Money(amount, "GBP")


@pytest.mark.parametrize("currency", ["gbp", "US", "GBP ", None])
def test_rejects_invalid_currency_codes(currency: object) -> None:
    with pytest.raises(ValueError, match="Currency"):
        Money(Decimal("1"), currency)


@pytest.mark.parametrize("amount", ["0", "0E-10", "0.01", "10.2300", "1E+4"])
def test_accepts_gbp_amounts_exactly_representable_in_whole_pence(amount: str) -> None:
    assert Money(Decimal(amount), "GBP").amount == Decimal(amount)


def test_rejects_zero_binary_payout() -> None:
    with pytest.raises(ValueError, match="Binary payout amount"):
        BinaryPayout(Money(Decimal(0), "GBP"))


def test_rejects_zero_annual_limit(policy: InsurancePolicy) -> None:
    with pytest.raises(ValueError, match="Annual coverage limit"):
        replace(policy, annual_limit=Money(Decimal(0), "GBP"))


def test_rejects_mismatched_policy_currency(policy: InsurancePolicy) -> None:
    with pytest.raises(ValueError, match="same currency"):
        replace(policy, annual_limit=Money(Decimal("100000.00"), "USD"))


def test_rejects_reversed_coverage_dates(policy: InsurancePolicy) -> None:
    with pytest.raises(ValueError, match="on or before"):
        replace(policy, coverage_start=date(2025, 1, 1))


def test_rejects_datetime_as_coverage_boundary(policy: InsurancePolicy) -> None:
    with pytest.raises(ValueError, match="local civil dates"):
        replace(policy, coverage_end=datetime(2024, 12, 31, 12))


def test_accepts_single_day_coverage(policy: InsurancePolicy) -> None:
    local_day = date(2024, 2, 29)
    single_day = replace(policy, coverage_start=local_day, coverage_end=local_day)

    assert single_day.covers(local_day)
    assert not single_day.covers(date(2024, 3, 1))


@pytest.mark.parametrize("triggered", [0, 1, "true", "", None])
def test_binary_payout_rejects_non_boolean_trigger(
    policy: InsurancePolicy, triggered: object
) -> None:
    with pytest.raises(ValueError, match="must be a boolean"):
        policy.payout.gross_amount(triggered)


def test_currency_validation_accepts_a_well_formed_code() -> None:
    assert Money(Decimal("1.00"), "ZZZ").currency == "ZZZ"
