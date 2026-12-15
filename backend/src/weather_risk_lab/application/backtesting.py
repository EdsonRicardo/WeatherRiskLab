from weather_risk_lab.domain.backtest import (
    BacktestResult,
    backtest,
    validate_backtest_period,
)
from weather_risk_lab.domain.policy import InsurancePolicy

from .weather_history import WeatherDataProvider, WeatherHistory, WeatherHistoryQuery


def backtest_weather_history(
    policy: InsurancePolicy, history: WeatherHistory
) -> BacktestResult:
    if history.query != _policy_query(policy):
        raise ValueError(
            "Weather history query must match the policy location, dates, and variable."
        )
    return backtest(policy, history.observations)


async def run_backtest(
    policy: InsurancePolicy, provider: WeatherDataProvider
) -> BacktestResult:
    validate_backtest_period(policy)
    history = await provider.fetch_history(_policy_query(policy))
    return backtest_weather_history(policy, history)


def _policy_query(policy: InsurancePolicy) -> WeatherHistoryQuery:
    return WeatherHistoryQuery(
        policy.location,
        policy.coverage_start,
        policy.coverage_end,
        policy.trigger.variable,
    )
