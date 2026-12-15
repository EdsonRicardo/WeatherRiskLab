import asyncio
import json
import sys
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from time import perf_counter

import httpx

from weather_risk_lab.application.backtesting import backtest_weather_history
from weather_risk_lab.application.weather_history import (
    WeatherHistoryQuery,
    WeatherProviderError,
)
from weather_risk_lab.domain.policy import BinaryPayout, InsurancePolicy, Money
from weather_risk_lab.domain.weather import (
    ComparisonOperator,
    Location,
    WeatherTrigger,
    WeatherVariable,
)
from weather_risk_lab.infrastructure.open_meteo import OpenMeteoWeatherProvider


async def main() -> int:
    policy = InsurancePolicy(
        location=Location("London, United Kingdom", 51.5074, -0.1278, "Europe/London"),
        trigger=WeatherTrigger(
            WeatherVariable.DAILY_PRECIPITATION, ComparisonOperator.GREATER_THAN, 20
        ),
        payout=BinaryPayout(Money(Decimal("10000.00"), "GBP")),
        annual_limit=Money(Decimal("100000.00"), "GBP"),
        coverage_start=date(2000, 1, 1),
        coverage_end=date(2024, 12, 31),
    )
    query = WeatherHistoryQuery(
        policy.location,
        policy.coverage_start,
        policy.coverage_end,
        policy.trigger.variable,
    )
    started = perf_counter()
    try:
        async with httpx.AsyncClient() as client:
            history = await OpenMeteoWeatherProvider(client).fetch_history(query)
        weather_finished = perf_counter()
        result = backtest_weather_history(policy, history)
        calculation_finished = perf_counter()
    except (ValueError, WeatherProviderError) as error:
        print(f"London backtest smoke test failed. {error}", file=sys.stderr)
        return 1

    report = {
        "annual_results": [asdict(annual) for annual in result.annual_results],
        "historical_metrics": {
            "currency": result.metrics.currency,
            **asdict(result.metrics),
        },
        "weather_history": {
            "requested_location": asdict(query.location),
            "start_date": query.start_date,
            "end_date": query.end_date,
            "hourly_observation_count": history.hourly_observation_count,
            "aggregation_method": history.aggregation_method,
            "timezone_database_version": history.timezone_database_version,
            "sources": [asdict(source) for source in history.sources],
        },
        "weather_retrieval_seconds": weather_finished - started,
        "backtesting_seconds": calculation_finished - weather_finished,
        "elapsed_seconds": calculation_finished - started,
    }
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
