from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from weather_risk_lab.domain.weather import (
    Location,
    WeatherObservation,
    WeatherVariable,
)


@dataclass(frozen=True)
class WeatherHistoryQuery:
    location: Location
    start_date: date
    end_date: date
    variable: WeatherVariable = WeatherVariable.DAILY_PRECIPITATION

    def __post_init__(self) -> None:
        if not isinstance(self.location, Location):
            raise ValueError("A weather history query requires a Location.")
        if type(self.start_date) is not date or type(self.end_date) is not date:
            raise ValueError("Weather history requires local civil dates.")
        if self.start_date > self.end_date:
            raise ValueError("Start date must be on or before end date.")
        if self.variable is not WeatherVariable.DAILY_PRECIPITATION:
            raise ValueError("Unsupported weather history variable.")


@dataclass(frozen=True)
class WeatherSource:
    provider: str
    endpoint: str
    requested_model: str
    confirmed_model: str | None
    requested_variable: str
    confirmed_unit: str
    requested_cell_selection: str
    requested_timezone: str
    requested_time_format: str
    utc_start_date: date
    utc_end_date: date
    grid_latitude: float
    grid_longitude: float
    response_timezone: str
    utc_offset_seconds: int
    timezone_abbreviation: str | None
    elevation_m: float | None
    retrieved_at: datetime


@dataclass(frozen=True)
class WeatherHistory:
    query: WeatherHistoryQuery
    observations: tuple[WeatherObservation, ...]
    sources: tuple[WeatherSource, ...]
    aggregation_method: str
    hourly_observation_count: int
    timezone_database_version: str | None


class WeatherProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class WeatherDataProvider(Protocol):
    async def fetch_history(self, query: WeatherHistoryQuery) -> WeatherHistory: ...
