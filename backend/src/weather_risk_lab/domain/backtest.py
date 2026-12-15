from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._decimal import add_amounts, burn_rate, statistical_ratio
from .payout import AnnualCoverageState, calculate_payout
from .policy import InsurancePolicy, Money
from .weather import WeatherObservation


@dataclass(frozen=True)
class AnnualBacktestResult:
    year: int
    observed_days: int
    triggered_days: int
    positive_payable_days: int
    gross_payout: Money
    actual_payout: Money
    annual_coverage_limit: Money
    coverage_exhausted: bool


@dataclass(frozen=True)
class HistoricalRiskMetrics:
    years_analyzed: int
    total_observations: int
    total_triggered_days: int
    total_positive_payable_days: int
    total_gross_payout: Money
    total_actual_payout: Money
    expected_annual_loss: Decimal
    historical_burn_rate: Decimal
    annual_trigger_probability: Decimal
    maximum_annual_payout: Money
    years_with_exhausted_coverage: int
    annual_coverage_exhaustion_frequency: Decimal
    empirical_return_period: Decimal | None

    @property
    def currency(self) -> str:
        """Currency of the monetary metrics, including expected annual loss."""
        return self.total_actual_payout.currency


@dataclass(frozen=True)
class BacktestResult:
    annual_results: tuple[AnnualBacktestResult, ...]
    metrics: HistoricalRiskMetrics


def validate_backtest_period(policy: InsurancePolicy) -> None:
    start = policy.coverage_start
    end = policy.coverage_end
    if (start.month, start.day) != (1, 1) or (end.month, end.day) != (12, 31):
        raise ValueError(
            "Backtesting requires coverage from January 1 through December 31."
        )


def backtest(
    policy: InsurancePolicy, observations: Iterable[WeatherObservation]
) -> BacktestResult:
    """Consume a complete, ordered series of civil days exactly once."""
    validate_backtest_period(policy)
    first = policy.coverage_start.toordinal()
    last = policy.coverage_end.toordinal()
    expected = first
    limit = policy.annual_limit
    zero = Money(Decimal(0), limit.currency)
    state = AnnualCoverageState(policy.coverage_start.year, zero)
    annual_results = []
    gross = zero.amount
    observed_days = triggered_days = positive_payable_days = 0

    for observation in observations:
        if expected > last:
            raise ValueError(
                "Observation series extends beyond the policy coverage end."
            )
        if not isinstance(observation, WeatherObservation):
            raise ValueError(
                "A valid weather observation is required for each civil day."
            )
        if observation.date.toordinal() != expected:
            raise ValueError(
                f"Expected observation on {date.fromordinal(expected)}, "
                f"got {observation.date}."
            )

        daily = calculate_payout(policy, observation, state)
        gross = add_amounts(gross, daily.gross_amount.amount)
        paid = Money(
            add_amounts(state.paid.amount, daily.payable_amount.amount), limit.currency
        )
        state = AnnualCoverageState(state.year, paid)
        observed_days += 1
        triggered_days += daily.triggered
        positive_payable_days += daily.payable_amount.amount > 0

        if (observation.date.month, observation.date.day) == (12, 31):
            annual_results.append(
                AnnualBacktestResult(
                    state.year,
                    observed_days,
                    triggered_days,
                    positive_payable_days,
                    Money(gross, limit.currency),
                    paid,
                    limit,
                    paid == limit,
                )
            )
            if expected < last:
                state = AnnualCoverageState(state.year + 1, zero)
                gross = zero.amount
                observed_days = triggered_days = positive_payable_days = 0
        expected += 1

    if expected == first:
        raise ValueError("The observation series is empty.")
    if expected <= last:
        raise ValueError(f"Missing observation on {date.fromordinal(expected)}.")

    return BacktestResult(
        tuple(annual_results), _historical_metrics(annual_results, limit)
    )


def _historical_metrics(
    annual_results: list[AnnualBacktestResult], limit: Money
) -> HistoricalRiskMetrics:
    years = len(annual_results)
    triggered_years = sum(result.triggered_days > 0 for result in annual_results)
    exhausted_years = sum(result.coverage_exhausted for result in annual_results)
    total_gross = Decimal(0)
    total_actual = Decimal(0)
    for result in annual_results:
        total_gross = add_amounts(total_gross, result.gross_payout.amount)
        total_actual = add_amounts(total_actual, result.actual_payout.amount)

    return HistoricalRiskMetrics(
        years_analyzed=years,
        total_observations=sum(result.observed_days for result in annual_results),
        total_triggered_days=sum(result.triggered_days for result in annual_results),
        total_positive_payable_days=sum(
            result.positive_payable_days for result in annual_results
        ),
        total_gross_payout=Money(total_gross, limit.currency),
        total_actual_payout=Money(total_actual, limit.currency),
        expected_annual_loss=statistical_ratio(total_actual, Decimal(years)),
        historical_burn_rate=burn_rate(total_actual, limit.amount, years),
        annual_trigger_probability=statistical_ratio(
            Decimal(triggered_years), Decimal(years)
        ),
        maximum_annual_payout=max(
            annual_results, key=lambda result: result.actual_payout.amount
        ).actual_payout,
        years_with_exhausted_coverage=exhausted_years,
        annual_coverage_exhaustion_frequency=statistical_ratio(
            Decimal(exhausted_years), Decimal(years)
        ),
        empirical_return_period=(
            statistical_ratio(Decimal(years), Decimal(triggered_years))
            if triggered_years
            else None
        ),
    )
