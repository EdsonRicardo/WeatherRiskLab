from datetime import UTC, date, datetime, timedelta

import pytest

from weather_risk_lab.application.weather_history import (
    WeatherHistory,
    WeatherHistoryQuery,
    WeatherSource,
)
from weather_risk_lab.domain.weather import WeatherObservation


class SyntheticWeatherProvider:
    def __init__(self) -> None:
        self.queries: list[WeatherHistoryQuery] = []

    async def fetch_history(self, query: WeatherHistoryQuery) -> WeatherHistory:
        self.queries.append(query)
        synthetic_trigger_counts = {2020: 3, 2022: 12, 2023: 5, 2024: 2}
        observations = []
        for ordinal in range(
            query.start_date.toordinal(), query.end_date.toordinal() + 1
        ):
            day = date.fromordinal(ordinal)
            year_index = (day - date(day.year, 1, 1)).days
            value = (
                21.0 if year_index < synthetic_trigger_counts.get(day.year, 0) else 20.0
            )
            observations.append(
                WeatherObservation(query.location, day, query.variable, "mm", value)
            )
        sources = (
            WeatherSource(
                provider="Open-Meteo",
                endpoint="https://archive-api.open-meteo.com/v1/archive",
                requested_model="era5",
                confirmed_model=None,
                requested_variable="precipitation",
                confirmed_unit="mm",
                requested_cell_selection="land",
                requested_timezone="GMT",
                requested_time_format="iso8601",
                utc_start_date=query.start_date,
                utc_end_date=query.end_date + timedelta(days=1),
                grid_latitude=51.5,
                grid_longitude=-0.25,
                response_timezone="GMT",
                utc_offset_seconds=0,
                timezone_abbreviation=None,
                elevation_m=41.0,
                retrieved_at=datetime(2025, 1, 15, 12, tzinfo=UTC),
            ),
        )
        return WeatherHistory(
            query,
            tuple(observations),
            sources,
            "local_civil_day_from_utc_hour_ending_precipitation",
            len(observations) * 24,
            "2026f",
        )


@pytest.fixture
def weather_provider() -> SyntheticWeatherProvider:
    return SyntheticWeatherProvider()
