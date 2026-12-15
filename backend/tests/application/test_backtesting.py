import asyncio
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from weather_risk_lab.application.backtesting import (
    backtest_weather_history,
    run_backtest,
    run_backtest_with_history,
)
from weather_risk_lab.application.weather_history import (
    WeatherHistory,
    WeatherHistoryQuery,
    WeatherProviderError,
)
from weather_risk_lab.domain.backtest import backtest
from weather_risk_lab.domain.policy import BinaryPayout, InsurancePolicy, Money
from weather_risk_lab.domain.weather import (
    ComparisonOperator,
    Location,
    WeatherObservation,
    WeatherTrigger,
    WeatherVariable,
)


class FakeWeatherProvider:
    def __init__(self, response: WeatherHistory | WeatherProviderError) -> None:
        self.response = response
        self.queries: list[WeatherHistoryQuery] = []

    async def fetch_history(self, query: WeatherHistoryQuery) -> WeatherHistory:
        self.queries.append(query)
        if isinstance(self.response, WeatherProviderError):
            raise self.response
        return self.response


@pytest.fixture
def policy() -> InsurancePolicy:
    return InsurancePolicy(
        Location("Synthetic location", 51.5074, -0.1278, "Europe/London"),
        WeatherTrigger(
            WeatherVariable.DAILY_PRECIPITATION, ComparisonOperator.GREATER_THAN, 20
        ),
        BinaryPayout(Money(Decimal("10000"), "GBP")),
        Money(Decimal("100000"), "GBP"),
        date(2024, 1, 1),
        date(2024, 12, 31),
    )


@pytest.fixture
def synthetic_history(policy: InsurancePolicy) -> WeatherHistory:
    query = WeatherHistoryQuery(
        policy.location, policy.coverage_start, policy.coverage_end
    )
    observations = tuple(
        WeatherObservation(
            query.location, date.fromordinal(ordinal), query.variable, "mm", 21.0
        )
        for ordinal in range(
            query.start_date.toordinal(), query.end_date.toordinal() + 1
        )
    )
    return WeatherHistory(query, observations, (), "synthetic_daily_values", 0, None)


def test_fetches_matching_weather_history_once(
    policy: InsurancePolicy, synthetic_history: WeatherHistory
) -> None:
    provider = FakeWeatherProvider(synthetic_history)

    fetched = asyncio.run(run_backtest(policy, provider))
    preloaded = backtest_weather_history(policy, synthetic_history)
    domain = backtest(policy, synthetic_history.observations)

    assert provider.queries == [synthetic_history.query]
    assert fetched == preloaded == domain


def test_partial_year_is_rejected_before_request(
    policy: InsurancePolicy, synthetic_history: WeatherHistory
) -> None:
    provider = FakeWeatherProvider(synthetic_history)
    policy = replace(policy, coverage_end=date(2024, 6, 30))

    with pytest.raises(ValueError, match="December 31"):
        asyncio.run(run_backtest(policy, provider))

    assert provider.queries == []


@pytest.mark.parametrize(
    "changes",
    [
        {"start_date": date(2023, 1, 1)},
        {"end_date": date(2025, 12, 31)},
        {
            "location": Location(
                "Different location name", 51.5074, -0.1278, "Europe/London"
            )
        },
    ],
)
def test_rejects_incompatible_weather_query(
    policy: InsurancePolicy,
    synthetic_history: WeatherHistory,
    changes: dict[str, object],
) -> None:
    history = replace(
        synthetic_history, query=replace(synthetic_history.query, **changes)
    )
    provider = FakeWeatherProvider(history)

    with pytest.raises(ValueError, match="Weather history query must match"):
        backtest_weather_history(policy, history)
    with pytest.raises(ValueError, match="Weather history query must match"):
        asyncio.run(run_backtest(policy, provider))

    assert provider.queries == [synthetic_history.query]


def test_validates_observations_even_when_weather_query_matches(
    policy: InsurancePolicy, synthetic_history: WeatherHistory
) -> None:
    history = replace(
        synthetic_history, observations=synthetic_history.observations[1:]
    )

    with pytest.raises(ValueError, match="Expected observation on 2024-01-01"):
        backtest_weather_history(policy, history)


def test_provider_failure_propagates(policy: InsurancePolicy) -> None:
    failure = WeatherProviderError(
        "Synthetic provider failure", status_code=503, retry_after="60"
    )
    provider = FakeWeatherProvider(failure)

    with pytest.raises(WeatherProviderError) as raised:
        asyncio.run(run_backtest(policy, provider))

    assert raised.value is failure
    assert len(provider.queries) == 1


def test_backtest_run_retains_exact_history_and_effective_policy(
    policy: InsurancePolicy, synthetic_history: WeatherHistory
) -> None:
    provider = FakeWeatherProvider(synthetic_history)

    run = asyncio.run(run_backtest_with_history(policy, provider))

    assert provider.queries == [synthetic_history.query]
    assert run.policy is policy
    assert run.history is synthetic_history
    assert run.result == backtest(policy, synthetic_history.observations)
