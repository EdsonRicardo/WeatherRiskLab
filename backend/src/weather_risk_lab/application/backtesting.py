from dataclasses import dataclass

from weather_risk_lab.domain.backtest import (
    BacktestResult,
    backtest,
    validate_backtest_period,
)
from weather_risk_lab.domain.policy import InsurancePolicy

from ._worker import run_sync
from .weather_history import WeatherDataProvider, WeatherHistory, WeatherHistoryQuery


@dataclass(frozen=True)
class BacktestRun:
    policy: InsurancePolicy
    result: BacktestResult
    history: WeatherHistory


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
    return (await run_backtest_with_history(policy, provider)).result


async def run_backtest_with_history(
    policy: InsurancePolicy,
    provider: WeatherDataProvider,
    *,
    query: WeatherHistoryQuery | None = None,
) -> BacktestRun:
    validate_backtest_period(policy)
    policy_query = _policy_query(policy)
    if query is not None and query != policy_query:
        raise ValueError("Weather history query must match the policy.")
    history = await provider.fetch_history(query if query is not None else policy_query)
    result = await run_sync(backtest_weather_history, policy, history)
    return BacktestRun(policy, result, history)


def _policy_query(policy: InsurancePolicy) -> WeatherHistoryQuery:
    return WeatherHistoryQuery(
        policy.location,
        policy.coverage_start,
        policy.coverage_end,
        policy.trigger.variable,
    )
