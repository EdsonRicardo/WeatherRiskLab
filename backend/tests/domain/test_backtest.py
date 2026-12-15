from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from decimal import (
    MAX_EMAX,
    ROUND_DOWN,
    Clamped,
    Decimal,
    Inexact,
    Rounded,
    Subnormal,
    Underflow,
    localcontext,
)

import pytest

from weather_risk_lab.domain.backtest import (
    AnnualBacktestResult,
    HistoricalRiskMetrics,
    backtest,
)
from weather_risk_lab.domain.policy import BinaryPayout, InsurancePolicy, Money
from weather_risk_lab.domain.weather import Location, WeatherObservation


def synthetic_daily_series(
    policy: InsurancePolicy, triggered_by_year: dict[int, int]
) -> Iterator[WeatherObservation]:
    for ordinal in range(
        policy.coverage_start.toordinal(), policy.coverage_end.toordinal() + 1
    ):
        day = date.fromordinal(ordinal)
        triggered = day.timetuple().tm_yday <= triggered_by_year.get(day.year, 0)
        yield WeatherObservation(
            policy.location,
            day,
            policy.trigger.variable,
            "mm",
            21.0 if triggered else 0.0,
        )


@pytest.fixture
def five_year_policy(policy: InsurancePolicy) -> InsurancePolicy:
    return replace(policy, coverage_start=date(2020, 1, 1))


@pytest.fixture
def one_year_policy(policy: InsurancePolicy) -> InsurancePolicy:
    return replace(policy, coverage_start=date(2024, 1, 1))


def test_five_year_synthetic_reference_scenario(
    five_year_policy: InsurancePolicy,
) -> None:
    series = synthetic_daily_series(
        five_year_policy, {2020: 3, 2022: 12, 2023: 5, 2024: 2}
    )

    result = backtest(five_year_policy, series)

    expected = [
        (2020, 366, 3, 3, "30000", "30000", False),
        (2021, 365, 0, 0, "0", "0", False),
        (2022, 365, 12, 10, "120000", "100000", True),
        (2023, 365, 5, 5, "50000", "50000", False),
        (2024, 366, 2, 2, "20000", "20000", False),
    ]
    assert result.annual_results == tuple(
        AnnualBacktestResult(
            year,
            observed,
            triggered,
            positive,
            Money(Decimal(gross), "GBP"),
            Money(Decimal(actual), "GBP"),
            five_year_policy.annual_limit,
            exhausted,
        )
        for year, observed, triggered, positive, gross, actual, exhausted in expected
    )
    assert result.metrics == HistoricalRiskMetrics(
        years_analyzed=5,
        total_observations=1827,
        total_triggered_days=22,
        total_positive_payable_days=20,
        total_gross_payout=Money(Decimal("220000"), "GBP"),
        total_actual_payout=Money(Decimal("200000"), "GBP"),
        expected_annual_loss=Decimal("40000"),
        historical_burn_rate=Decimal("0.40"),
        annual_trigger_probability=Decimal("0.80"),
        maximum_annual_payout=Money(Decimal("100000"), "GBP"),
        years_with_exhausted_coverage=1,
        annual_coverage_exhaustion_frequency=Decimal("0.20"),
        empirical_return_period=Decimal("1.25"),
    )
    assert result.metrics.currency == "GBP"
    assert next(series, None) is None


def test_no_trigger_years_are_included(five_year_policy: InsurancePolicy) -> None:
    result = backtest(five_year_policy, synthetic_daily_series(five_year_policy, {}))

    assert result.metrics.years_analyzed == 5
    assert result.metrics.total_observations == 1827
    assert (
        result.metrics.total_triggered_days
        == result.metrics.total_positive_payable_days
        == 0
    )
    assert (
        result.metrics.total_gross_payout.amount
        == result.metrics.total_actual_payout.amount
        == 0
    )
    assert (
        result.metrics.expected_annual_loss == result.metrics.historical_burn_rate == 0
    )
    assert result.metrics.maximum_annual_payout == Money(Decimal(0), "GBP")
    assert result.metrics.years_with_exhausted_coverage == 0
    assert result.metrics.annual_trigger_probability == 0
    assert result.metrics.annual_coverage_exhaustion_frequency == 0
    assert result.metrics.empirical_return_period is None


def test_trigger_probability_is_one_when_every_year_triggers(
    five_year_policy: InsurancePolicy,
) -> None:
    series = synthetic_daily_series(
        five_year_policy, dict.fromkeys(range(2020, 2025), 1)
    )

    metrics = backtest(five_year_policy, series).metrics

    assert metrics.annual_trigger_probability == metrics.empirical_return_period == 1
    assert metrics.total_triggered_days == metrics.total_positive_payable_days == 5


def test_leap_day_at_threshold_does_not_trigger(
    one_year_policy: InsurancePolicy,
) -> None:
    series = (
        replace(observation, value=20.0)
        if observation.date == date(2024, 2, 29)
        else observation
        for observation in synthetic_daily_series(one_year_policy, {})
    )

    (annual,) = backtest(one_year_policy, series).annual_results

    assert annual.observed_days == 366
    assert annual.triggered_days == 0


def test_leap_day_alone_can_trigger(one_year_policy: InsurancePolicy) -> None:
    series = (
        replace(observation, value=21.0)
        if observation.date == date(2024, 2, 29)
        else observation
        for observation in synthetic_daily_series(one_year_policy, {})
    )

    (annual,) = backtest(one_year_policy, series).annual_results

    assert annual.triggered_days == annual.positive_payable_days == 1
    assert annual.actual_payout == one_year_policy.payout.amount


def test_partial_daily_payment_exhaustion_and_yearly_reset(
    one_year_policy: InsurancePolicy,
) -> None:
    policy = replace(
        one_year_policy,
        coverage_start=date(2023, 1, 1),
        annual_limit=Money(Decimal("15000.25"), "GBP"),
    )
    series = (
        replace(observation, value=21.0)
        if observation.date == date(2023, 12, 31)
        else observation
        for observation in synthetic_daily_series(policy, {2023: 2, 2024: 1})
    )

    before_reset, after_reset = backtest(policy, series).annual_results

    assert before_reset.gross_payout.amount == Decimal("30000")
    assert before_reset.actual_payout.amount == Decimal("15000.25")
    assert before_reset.triggered_days == 3
    assert before_reset.positive_payable_days == 2
    assert before_reset.coverage_exhausted
    assert after_reset.actual_payout == policy.payout.amount
    assert after_reset.triggered_days == after_reset.positive_payable_days == 1
    assert not after_reset.coverage_exhausted


def test_actual_payout_equal_to_gross_can_exhaust_limit(
    one_year_policy: InsurancePolicy,
) -> None:
    result = backtest(
        one_year_policy, synthetic_daily_series(one_year_policy, {2024: 10})
    )

    (annual,) = result.annual_results
    assert annual.actual_payout == annual.gross_payout == annual.annual_coverage_limit
    assert annual.coverage_exhausted
    assert result.metrics.annual_coverage_exhaustion_frequency == 1


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"coverage_start": date(2024, 1, 2)}, "January 1"),
        ({"coverage_end": date(2024, 12, 30)}, "December 31"),
    ],
)
def test_backtest_rejects_policies_with_partial_years(
    one_year_policy: InsurancePolicy, changes: dict[str, date], message: str
) -> None:
    seasonal_policy = replace(one_year_policy, **changes)
    assert seasonal_policy.covers(seasonal_policy.coverage_start)

    with pytest.raises(ValueError, match=message):
        backtest(seasonal_policy, ())


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("empty", "empty"),
        ("missing_start", "Expected observation on 2024-01-01"),
        ("missing_leap_day", "Expected observation on 2024-02-29"),
        ("missing_end", "Missing observation on 2024-12-31"),
        ("duplicate", "Expected observation on 2024-01-02, got 2024-01-01"),
        ("unordered", "Expected observation on 2024-01-01, got 2024-01-02"),
        ("before_start", "Expected observation on 2024-01-01, got 2023-12-31"),
        ("extra_day", "extends beyond"),
        ("duplicate_last", "extends beyond"),
        ("missing_observation", "valid weather observation"),
        ("wrong_location", "location must match"),
    ],
)
def test_backtest_rejects_invalid_synthetic_series(
    one_year_policy: InsurancePolicy, mutation: str, message: str
) -> None:
    series = list(synthetic_daily_series(one_year_policy, {}))
    if mutation == "empty":
        series.clear()
    elif mutation == "missing_start":
        series.pop(0)
    elif mutation == "missing_leap_day":
        series.pop(59)
    elif mutation == "missing_end":
        series.pop()
    elif mutation == "duplicate":
        series.insert(0, series[0])
    elif mutation == "unordered":
        series[0], series[1] = series[1], series[0]
    elif mutation == "before_start":
        series.insert(0, replace(series[0], date=date(2023, 12, 31)))
    elif mutation == "extra_day":
        series.append(replace(series[-1], date=date(2025, 1, 1)))
    elif mutation == "duplicate_last":
        series.append(series[-1])
    elif mutation == "missing_observation":
        series[0] = None
    elif mutation == "wrong_location":
        series[0] = replace(
            series[0], location=Location("Other", 51.5074, -0.1278, "Europe/London")
        )

    with pytest.raises(ValueError, match=message):
        backtest(one_year_policy, iter(series))


def test_rejects_observation_with_invalid_variable(
    one_year_policy: InsurancePolicy,
) -> None:
    series = synthetic_daily_series(one_year_policy, {})
    synthetic = next(series)
    # Simulate an object from an untrusted source bypassing dataclass construction.
    object.__setattr__(synthetic, "variable", "temperature")

    with pytest.raises(ValueError, match="different weather variables"):
        backtest(one_year_policy, iter([synthetic]))


@pytest.mark.parametrize("year", [1, 9999])
def test_supported_calendar_boundaries_allow_one_complete_year(
    one_year_policy: InsurancePolicy, year: int
) -> None:
    policy = replace(
        one_year_policy,
        coverage_start=date(year, 1, 1),
        coverage_end=date(year, 12, 31),
    )
    results = backtest(policy, synthetic_daily_series(policy, {})).annual_results

    assert len(results) == 1
    assert results[0].year == year
    assert results[0].observed_days == 365


def test_extra_observation_at_maximum_calendar_date_is_rejected(
    one_year_policy: InsurancePolicy,
) -> None:
    policy = replace(
        one_year_policy, coverage_start=date(9999, 1, 1), coverage_end=date.max
    )
    series = list(synthetic_daily_series(policy, {}))

    with pytest.raises(ValueError, match="extends beyond"):
        backtest(policy, iter([*series, series[-1]]))


def test_repeated_execution_is_deterministic_and_inputs_are_unchanged(
    one_year_policy: InsurancePolicy,
) -> None:
    class SinglePass:
        def __init__(self, observations: tuple[WeatherObservation, ...]) -> None:
            self.observations = observations
            self.iterated = False

        def __iter__(self) -> Iterator[WeatherObservation]:
            assert not self.iterated
            self.iterated = True
            return iter(self.observations)

    series = tuple(synthetic_daily_series(one_year_policy, {2024: 12}))
    original = tuple(replace(observation) for observation in series)

    first = backtest(one_year_policy, SinglePass(series))
    second = backtest(one_year_policy, SinglePass(series))

    assert first == second
    assert series == original
    assert one_year_policy.annual_limit.amount == Decimal("100000.00")


def test_fractional_penny_metrics_are_calculated_from_exact_totals(
    one_year_policy: InsurancePolicy,
) -> None:
    policy = replace(
        one_year_policy,
        coverage_start=date(2022, 1, 1),
        payout=BinaryPayout(Money(Decimal("0.01"), "GBP")),
        annual_limit=Money(Decimal("0.03"), "GBP"),
    )
    series = tuple(synthetic_daily_series(policy, {2022: 1}))

    metrics = backtest(policy, series).metrics

    assert metrics.total_actual_payout == Money(Decimal("0.01"), "GBP")
    assert metrics.expected_annual_loss == Decimal(
        "0.003333333333333333333333333333333333"
    )
    assert metrics.historical_burn_rate == Decimal(
        "0.1111111111111111111111111111111111"
    )
    assert metrics.annual_trigger_probability == Decimal(
        "0.3333333333333333333333333333333333"
    )
    assert metrics.empirical_return_period == Decimal(3)
    assert metrics.currency == "GBP"


@pytest.mark.parametrize(
    ("amount", "rounded"),
    [
        ("1234567890123456789012345678901234.50", "1234567890123456789012345678901234"),
        ("1234567890123456789012345678901235.50", "1234567890123456789012345678901236"),
    ],
)
def test_expected_annual_loss_uses_half_even_at_34_significant_digits(
    one_year_policy: InsurancePolicy, amount: str, rounded: str
) -> None:
    money = Money(Decimal(amount), "GBP")
    policy = replace(one_year_policy, payout=BinaryPayout(money), annual_limit=money)

    metrics = backtest(policy, synthetic_daily_series(policy, {2024: 1})).metrics

    assert metrics.expected_annual_loss == Decimal(rounded)
    assert metrics.total_actual_payout == money


def test_exact_and_derived_values_ignore_modified_decimal_context(
    one_year_policy: InsurancePolicy,
) -> None:
    policy = replace(
        one_year_policy,
        coverage_start=date(2022, 1, 1),
        payout=BinaryPayout(Money(Decimal("40000.17"), "GBP")),
        annual_limit=Money(Decimal("90000.19"), "GBP"),
    )
    series = tuple(synthetic_daily_series(policy, {2022: 3, 2023: 2}))
    expected = backtest(policy, series)

    with localcontext() as context:
        context.prec = 2
        context.rounding = ROUND_DOWN
        context.Emax = 2
        context.Emin = -1
        context.clamp = 1
        for signal in (Clamped, Inexact, Rounded, Subnormal, Underflow):
            context.traps[signal] = True
        result = backtest(policy, series)
        assert not any(context.flags.values())

    assert result == expected
    assert result.metrics.total_gross_payout.amount == Decimal("200000.85")
    assert result.metrics.total_actual_payout.amount == Decimal("170000.53")
    assert result.metrics.expected_annual_loss == Decimal(
        "56666.84333333333333333333333333333"
    )


def test_preserves_over_34_significant_digits_in_exact_historical_totals(
    one_year_policy: InsurancePolicy,
) -> None:
    payout = Money(Decimal("1234567890123456789012345678901234.51"), "GBP")
    policy = replace(
        one_year_policy,
        coverage_start=date(2023, 1, 1),
        payout=BinaryPayout(payout),
        annual_limit=Money(Decimal("1E+35"), "GBP"),
    )

    result = backtest(policy, synthetic_daily_series(policy, {2023: 2, 2024: 1}))

    exact = Money(Decimal("3703703670370370367037037036703703.53"), "GBP")
    assert (
        result.metrics.total_gross_payout == result.metrics.total_actual_payout == exact
    )


def test_burn_rate_handles_limit_near_maximum_decimal_exponent(
    one_year_policy: InsurancePolicy,
) -> None:
    limit = Money(Decimal(f"9E+{MAX_EMAX}"), "GBP")
    payout = Money(Decimal(f"3E+{MAX_EMAX}"), "GBP")
    policy = replace(
        one_year_policy,
        coverage_start=date(2023, 1, 1),
        payout=BinaryPayout(payout),
        annual_limit=limit,
    )

    metrics = backtest(policy, synthetic_daily_series(policy, {2023: 1})).metrics

    assert metrics.historical_burn_rate == Decimal(
        "0.1666666666666666666666666666666667"
    )


def test_exact_overflow_fails_explicitly(one_year_policy: InsurancePolicy) -> None:
    maximum_scale = Money(Decimal(f"9E+{MAX_EMAX}"), "GBP")
    policy = replace(
        one_year_policy, payout=BinaryPayout(maximum_scale), annual_limit=maximum_scale
    )

    with pytest.raises(ValueError, match="Exact monetary total exceeds"):
        backtest(policy, synthetic_daily_series(policy, {2024: 2}))
