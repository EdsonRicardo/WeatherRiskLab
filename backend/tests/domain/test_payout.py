from copy import deepcopy
from dataclasses import replace
from datetime import date, datetime
from decimal import (
    MAX_EMAX,
    MIN_ETINY,
    ROUND_UP,
    Decimal,
    Inexact,
    Rounded,
    localcontext,
)

import pytest

from weather_risk_lab.domain.payout import (
    AnnualCoverageState,
    DailyPayout,
    calculate_payout,
)
from weather_risk_lab.domain.policy import BinaryPayout, InsurancePolicy, Money
from weather_risk_lab.domain.weather import WeatherObservation


@pytest.mark.parametrize(
    ("precipitation", "triggered", "expected_amount"),
    [
        (0, False, "0.00"),
        (19.99, False, "0.00"),
        (20.00, False, "0.00"),
        (20.01, True, "10000.00"),
        (35, True, "10000.00"),
    ],
)
def test_strict_threshold_and_binary_payout(
    policy: InsurancePolicy,
    synthetic_observation: WeatherObservation,
    coverage: AnnualCoverageState,
    precipitation: float,
    triggered: bool,
    expected_amount: str,
) -> None:
    observation = replace(synthetic_observation, value=precipitation)

    result = calculate_payout(policy, observation, coverage)

    assert result.date == observation.date
    assert result.triggered is triggered
    assert result.gross_amount == Money(Decimal(expected_amount), "GBP")
    assert result.payable_amount == result.gross_amount


@pytest.mark.parametrize(
    ("paid", "expected_amount"),
    [
        ("90000.00", "10000.00"),
        ("95000.00", "5000.00"),
        ("99999.99", "0.01"),
        ("100000.00", "0.00"),
    ],
)
def test_caps_payable_amount_and_preserves_trigger_and_gross(
    policy: InsurancePolicy,
    synthetic_observation: WeatherObservation,
    paid: str,
    expected_amount: str,
) -> None:
    coverage = AnnualCoverageState(2024, Money(Decimal(paid), "GBP"))

    result = calculate_payout(policy, synthetic_observation, coverage)

    assert result.triggered
    assert result.gross_amount == Money(Decimal("10000.00"), "GBP")
    assert result.payable_amount == Money(Decimal(expected_amount), "GBP")


def test_applies_limit_when_daily_payout_exceeds_unused_coverage(
    policy: InsurancePolicy,
    synthetic_observation: WeatherObservation,
    coverage: AnnualCoverageState,
) -> None:
    policy = replace(policy, annual_limit=Money(Decimal("8000.00"), "GBP"))

    result = calculate_payout(policy, synthetic_observation, coverage)

    assert result.gross_amount == Money(Decimal("10000.00"), "GBP")
    assert result.payable_amount == Money(Decimal("8000.00"), "GBP")


@pytest.mark.parametrize(
    "day", [date(2000, 1, 1), date(2024, 12, 31), date(2024, 2, 29)]
)
def test_pays_on_inclusive_coverage_boundaries_and_leap_day(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation, day: date
) -> None:
    observation = replace(synthetic_observation, date=day)
    coverage = AnnualCoverageState(day.year, Money(Decimal(0), "GBP"))

    assert (
        calculate_payout(policy, observation, coverage).payable_amount
        == policy.payout.amount
    )


@pytest.mark.parametrize("day", [date(1999, 12, 31), date(2025, 1, 1)])
def test_rejects_observations_outside_coverage_even_below_trigger(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation, day: date
) -> None:
    observation = replace(synthetic_observation, date=day, value=0)
    coverage = AnnualCoverageState(day.year, Money(Decimal(0), "GBP"))

    with pytest.raises(ValueError, match="outside the policy coverage period"):
        calculate_payout(policy, observation, coverage)


def test_new_calendar_year_requires_fresh_annual_coverage(
    policy: InsurancePolicy,
    synthetic_observation: WeatherObservation,
    coverage: AnnualCoverageState,
) -> None:
    prior_year = AnnualCoverageState(2023, policy.annual_limit)
    year_end = replace(synthetic_observation, date=date(2023, 12, 31))
    year_start = replace(synthetic_observation, date=date(2024, 1, 1))

    assert calculate_payout(policy, year_end, prior_year).payable_amount.amount == 0
    with pytest.raises(ValueError, match="Coverage year"):
        calculate_payout(policy, year_start, prior_year)
    assert (
        calculate_payout(policy, year_start, coverage).payable_amount
        == policy.payout.amount
    )


@pytest.mark.parametrize("year", [0, 10000, True, 2024.0])
def test_rejects_invalid_coverage_year(year: int) -> None:
    with pytest.raises(ValueError, match="Coverage year"):
        AnnualCoverageState(year, Money(Decimal(0), "GBP"))


def test_rejects_missing_coverage_paid_amount() -> None:
    with pytest.raises(ValueError, match="Paid amount"):
        AnnualCoverageState(2024, None)


@pytest.mark.parametrize(
    ("year", "amount", "currency", "message"),
    [
        (2023, "0.00", "GBP", "Coverage year"),
        (2024, "0.00", "USD", "policy currency"),
        (2024, "100000.01", "GBP", "must not exceed"),
    ],
)
def test_validates_coverage_state_even_below_trigger(
    policy: InsurancePolicy,
    synthetic_observation: WeatherObservation,
    year: int,
    amount: str,
    currency: str,
    message: str,
) -> None:
    observation = replace(synthetic_observation, value=0)
    coverage = AnnualCoverageState(year, Money(Decimal(amount), currency))

    with pytest.raises(ValueError, match=message):
        calculate_payout(policy, observation, coverage)


def test_rejects_missing_observation_with_exhausted_coverage(
    policy: InsurancePolicy,
) -> None:
    coverage = AnnualCoverageState(2024, policy.annual_limit)

    with pytest.raises(ValueError, match="weather observation is required"):
        calculate_payout(policy, None, coverage)


def test_rejects_incompatible_location_even_below_trigger(
    policy: InsurancePolicy,
    synthetic_observation: WeatherObservation,
    coverage: AnnualCoverageState,
) -> None:
    other_timezone = replace(synthetic_observation.location, timezone="Europe/Paris")
    observation = replace(synthetic_observation, location=other_timezone, value=0)

    with pytest.raises(ValueError, match="location must match"):
        calculate_payout(policy, observation, coverage)


def test_cap_is_exact_under_caller_decimal_context(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation
) -> None:
    coverage = AnnualCoverageState(2024, Money(Decimal("95123.45"), "GBP"))

    with localcontext() as context:
        context.prec = 2
        context.Emax = 2
        context.rounding = ROUND_UP
        context.traps[Inexact] = True
        context.traps[Rounded] = True
        result = calculate_payout(policy, synthetic_observation, coverage)

    assert result.payable_amount == Money(Decimal("4876.55"), "GBP")


def test_repeated_calculation_has_identical_result_and_leaves_inputs_unchanged(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation
) -> None:
    coverage = AnnualCoverageState(2024, Money(Decimal("95000.00"), "GBP"))
    original_policy = deepcopy(policy)
    original_observation = deepcopy(synthetic_observation)
    original_coverage = deepcopy(coverage)

    first = calculate_payout(policy, synthetic_observation, coverage)
    second = calculate_payout(policy, synthetic_observation, coverage)

    assert first == second
    assert policy == original_policy
    assert synthetic_observation == original_observation
    assert coverage == original_coverage


@pytest.mark.parametrize(
    ("triggered", "gross", "payable"),
    [(False, "0", "0"), (True, "10", "0"), (True, "10", "5"), (True, "10", "10")],
)
def test_daily_payout_accepts_consistent_amounts(
    triggered: bool, gross: str, payable: str
) -> None:
    gross_money = Money(Decimal(gross), "GBP")
    payable_money = Money(Decimal(payable), "GBP")

    payout = DailyPayout(date(2024, 2, 29), triggered, gross_money, payable_money)

    assert payout.gross_amount == gross_money
    assert payout.payable_amount == payable_money


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"date": datetime(2024, 2, 29, 12)}, "local civil date"),
        ({"date": "2024-02-29"}, "local civil date"),
        ({"triggered": 1}, "must be a boolean"),
        ({"triggered": "true"}, "must be a boolean"),
        ({"gross_amount": Decimal("10")}, "must be Money"),
        ({"payable_amount": None}, "must be Money"),
        ({"payable_amount": Money(Decimal("5"), "USD")}, "same currency"),
        ({"payable_amount": Money(Decimal("11"), "GBP")}, "must not exceed"),
        ({"triggered": False}, "positive exactly when triggered"),
        (
            {
                "triggered": True,
                "gross_amount": Money(Decimal("0"), "GBP"),
                "payable_amount": Money(Decimal("0"), "GBP"),
            },
            "positive exactly when triggered",
        ),
        (
            {"triggered": False, "gross_amount": Money(Decimal("0"), "GBP")},
            "must not exceed",
        ),
    ],
)
def test_daily_payout_rejects_inconsistent_inputs(
    changes: dict[str, object], message: str
) -> None:
    valid = DailyPayout(
        date(2024, 2, 29), True, Money(Decimal("10"), "GBP"), Money(Decimal("5"), "GBP")
    )

    with pytest.raises(ValueError, match=message):
        replace(valid, **changes)


@pytest.mark.parametrize("padding", ["", "0" * 1000])
def test_large_coverage_with_one_penny_remaining(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation, padding: str
) -> None:
    annual_limit = Money(Decimal(f"1000000000000000000000000000000.00{padding}"), "GBP")
    paid = Money(Decimal(f"999999999999999999999999999999.99{padding}"), "GBP")
    policy = replace(policy, annual_limit=annual_limit)

    result = calculate_payout(
        policy, synthetic_observation, AnnualCoverageState(2024, paid)
    )

    assert result.payable_amount == Money(Decimal("0.01"), "GBP")


def test_large_partial_payout_preserves_every_significant_digit(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation
) -> None:
    large_amount = Money(Decimal("1E+30"), "GBP")
    policy = replace(
        policy, annual_limit=large_amount, payout=BinaryPayout(large_amount)
    )
    paid = Money(Decimal("0.01" + "0" * 1000), "GBP")

    result = calculate_payout(
        policy, synthetic_observation, AnnualCoverageState(2024, paid)
    )

    assert result.payable_amount == Money(
        Decimal("999999999999999999999999999999.99"), "GBP"
    )


@pytest.mark.parametrize("paid_amount", [Decimal("0.01"), Decimal(f"0E{MIN_ETINY}")])
def test_extreme_annual_limit_still_pays_small_daily_gross(
    policy: InsurancePolicy,
    synthetic_observation: WeatherObservation,
    paid_amount: Decimal,
) -> None:
    policy = replace(policy, annual_limit=Money(Decimal(f"1E{MAX_EMAX}"), "GBP"))
    coverage = AnnualCoverageState(2024, Money(paid_amount, "GBP"))

    assert (
        calculate_payout(policy, synthetic_observation, coverage).payable_amount
        == policy.payout.amount
    )


def test_extreme_negative_decimal_exponent_preserves_exact_remaining_coverage(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation
) -> None:
    two_units = Money(Decimal(f"2E{MIN_ETINY}"), "USD")
    policy = replace(
        policy,
        annual_limit=Money(Decimal(f"3E{MIN_ETINY}"), "USD"),
        payout=BinaryPayout(two_units),
    )

    result = calculate_payout(
        policy, synthetic_observation, AnnualCoverageState(2024, two_units)
    )

    assert result.payable_amount == Money(Decimal(f"1E{MIN_ETINY}"), "USD")


def test_rejects_exact_payout_beyond_decimal_precision(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation
) -> None:
    large_amount = Money(Decimal(f"1E{MAX_EMAX}"), "GBP")
    policy = replace(
        policy, annual_limit=large_amount, payout=BinaryPayout(large_amount)
    )
    coverage = AnnualCoverageState(2024, Money(Decimal("0.01"), "GBP"))

    with pytest.raises(ValueError, match="exceeds supported Decimal precision"):
        calculate_payout(policy, synthetic_observation, coverage)


def test_extreme_limit_can_cover_gross_with_more_than_28_significant_digits(
    policy: InsurancePolicy, synthetic_observation: WeatherObservation
) -> None:
    annual_limit = Money(Decimal(f"1E{MAX_EMAX}"), "GBP")
    gross = Money(Decimal(f"{'9' * 29}E{MAX_EMAX - 29}"), "GBP")
    policy = replace(policy, annual_limit=annual_limit, payout=BinaryPayout(gross))
    coverage = AnnualCoverageState(2024, Money(Decimal("0.01"), "GBP"))

    assert (
        calculate_payout(policy, synthetic_observation, coverage).payable_amount
        == gross
    )
