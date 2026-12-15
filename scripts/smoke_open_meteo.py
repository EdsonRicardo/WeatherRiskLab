import asyncio
import json
import sys
from dataclasses import asdict
from datetime import date
from math import fsum
from time import perf_counter

import httpx

from weather_risk_lab.application.weather_history import (
    WeatherHistoryQuery,
    WeatherProviderError,
)
from weather_risk_lab.domain.weather import Location
from weather_risk_lab.infrastructure.open_meteo import OpenMeteoWeatherProvider


async def main() -> int:
    query = WeatherHistoryQuery(
        Location("London, United Kingdom", 51.5074, -0.1278, "Europe/London"),
        date(2000, 1, 1),
        date(2024, 12, 31),
    )
    started = perf_counter()
    requests = 0

    async def count_request(_request: httpx.Request) -> None:
        nonlocal requests
        requests += 1

    try:
        async with httpx.AsyncClient(
            event_hooks={"request": [count_request]}
        ) as client:
            history = await OpenMeteoWeatherProvider(client).fetch_history(query)
    except (ValueError, WeatherProviderError) as error:
        print(
            f"Open-Meteo smoke test failed after {requests} request attempt(s) "
            f"in {perf_counter() - started:.2f} seconds. {error}",
            file=sys.stderr,
        )
        return 1

    report = {
        "http_requests": requests,
        "hourly_observations_used": history.hourly_observation_count,
        "daily_observations": len(history.observations),
        "first_date": history.observations[0].date,
        "last_date": history.observations[-1].date,
        "total_precipitation_mm": fsum(
            observation.value for observation in history.observations
        ),
        "aggregation_method": history.aggregation_method,
        "requested_location": asdict(query.location),
        "requested_model": history.sources[0].requested_model,
        "timezone_database_version": history.timezone_database_version,
        "elapsed_seconds": perf_counter() - started,
        "sources": [asdict(source) for source in history.sources],
    }
    print(json.dumps(report, indent=2, default=lambda value: value.isoformat()))
    if (
        report["daily_observations"] != 9132
        or report["hourly_observations_used"] != 219168
        or report["first_date"] != query.start_date
        or report["last_date"] != query.end_date
    ):
        print("The London reference series has unexpected coverage.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
