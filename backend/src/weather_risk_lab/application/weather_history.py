from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise
from typing import Protocol

from weather_risk_lab.domain.weather import (
    Location,
    WeatherObservation,
    WeatherVariable,
)

from .provider_errors import ProviderError


@dataclass(frozen=True)
class CivilDayPlan:
    """A dense UTC series with an exclusive array offset for each local day."""

    timezone: str
    start_date: date
    end_date: date
    first_hour_end: datetime
    day_end_offsets: tuple[int, ...]

    def __post_init__(self) -> None:
        day_count = (self.end_date - self.start_date).days + 1
        if (
            self.first_hour_end.tzinfo is not UTC
            or self.first_hour_end.minute
            or self.first_hour_end.second
            or self.first_hour_end.microsecond
            or day_count < 1
            or type(self.day_end_offsets) is not tuple
            or len(self.day_end_offsets) != day_count
            or any(type(offset) is not int for offset in self.day_end_offsets)
            or self.day_end_offsets[0] <= 0
            or any(start >= end for start, end in pairwise(self.day_end_offsets))
        ):
            raise ValueError("A civil-day plan requires dense whole-hour UTC ranges.")

    @property
    def hour_count(self) -> int:
        return self.day_end_offsets[-1]

    @property
    def last_hour_end(self) -> datetime:
        return self.first_hour_end + timedelta(hours=self.hour_count - 1)

    def matches(self, query: "WeatherHistoryQuery") -> bool:
        return (
            self.timezone == query.location.timezone
            and self.start_date == query.start_date
            and self.end_date == query.end_date
        )


@dataclass(frozen=True)
class WeatherHistoryQuery:
    location: Location
    start_date: date
    end_date: date
    variable: WeatherVariable = WeatherVariable.DAILY_PRECIPITATION
    civil_day_plan: CivilDayPlan | None = field(
        default=None, compare=False, repr=False, kw_only=True
    )

    def __post_init__(self) -> None:
        if not isinstance(self.location, Location):
            raise ValueError("A weather history query requires a Location.")
        if type(self.start_date) is not date or type(self.end_date) is not date:
            raise ValueError("Weather history requires local civil dates.")
        if self.start_date > self.end_date:
            raise ValueError("Start date must be on or before end date.")
        if self.variable is not WeatherVariable.DAILY_PRECIPITATION:
            raise ValueError("Unsupported weather history variable.")
        if self.civil_day_plan is not None and not self.civil_day_plan.matches(self):
            raise ValueError("The civil-day plan must match the weather history query.")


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


class WeatherProviderError(ProviderError):
    pass


class WeatherHistoryInputError(ValueError):
    pass


class WeatherDataProvider(Protocol):
    async def fetch_history(self, query: WeatherHistoryQuery) -> WeatherHistory: ...
