import asyncio
from dataclasses import dataclass
from functools import partial

from weather_risk_lab.domain.backtest import (
    BacktestResult,
    backtest,
    validate_backtest_period,
)
from weather_risk_lab.domain.policy import InsurancePolicy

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
    policy: InsurancePolicy, provider: WeatherDataProvider
) -> BacktestRun:
    validate_backtest_period(policy)
    history = await provider.fetch_history(_policy_query(policy))
    worker = asyncio.get_running_loop().run_in_executor(
        None, partial(backtest_weather_history, policy, history)
    )
    try:
        result = await asyncio.shield(worker)
    except asyncio.CancelledError:
        # The caller retains its admission permit until synchronous work has finished.
        while not worker.done():
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not worker.cancelled():
            worker.exception()
        raise
    return BacktestRun(policy, result, history)


def _policy_query(policy: InsurancePolicy) -> WeatherHistoryQuery:
    return WeatherHistoryQuery(
        policy.location,
        policy.coverage_start,
        policy.coverage_end,
        policy.trigger.variable,
    )
