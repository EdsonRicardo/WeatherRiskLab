from collections.abc import Sequence
from datetime import UTC, datetime, time, timedelta
from itertools import pairwise
from math import fsum
from zoneinfo import ZoneInfo

from weather_risk_lab.application.weather_history import (
    WeatherHistoryInputError,
    WeatherHistoryQuery,
)
from weather_risk_lab.domain.weather import WeatherObservation

HOUR = timedelta(hours=1)


def civil_day_boundaries(
    query: WeatherHistoryQuery, timezone: ZoneInfo
) -> tuple[datetime, ...]:
    """Resolve every local midnight, including the one after the last day, in UTC."""
    boundaries = []
    day_count = (query.end_date - query.start_date).days + 1
    for index in range(day_count + 1):
        try:
            day = query.start_date + timedelta(days=index)
            local = datetime.combine(day, time.min)
            candidates = {
                local.replace(tzinfo=timezone, fold=fold).astimezone(UTC)
                for fold in (0, 1)
            }
            valid = {
                utc
                for utc in candidates
                if utc.astimezone(timezone).replace(tzinfo=None) == local
            }
        except OverflowError as error:
            raise WeatherHistoryInputError(
                "Coverage dates exceed the supported calendar."
            ) from error

        if len(valid) != 1:
            raise WeatherHistoryInputError(
                f"Local midnight on {day} is ambiguous or nonexistent."
            )
        boundary = valid.pop()
        if boundary.minute or boundary.second or boundary.microsecond:
            raise WeatherHistoryInputError(
                f"Local midnight on {day} does not align with a UTC hour."
            )
        if boundaries and boundary <= boundaries[-1]:
            raise WeatherHistoryInputError(
                f"Local civil day before {day} has no positive duration."
            )
        boundaries.append(boundary)
    return tuple(boundaries)


def aggregate_daily_precipitation(
    query: WeatherHistoryQuery,
    boundaries: Sequence[datetime],
    hourly_amounts: Sequence[float],
) -> tuple[WeatherObservation, ...]:
    """Sum dense UTC hours, with each timestamp at the end of its interval."""
    day_count = (query.end_date - query.start_date).days + 1
    if len(boundaries) != day_count + 1:
        raise ValueError("Civil-day boundaries do not cover the requested dates.")
    if len(hourly_amounts) != (boundaries[-1] - boundaries[0]) // HOUR:
        raise ValueError(
            "Hourly precipitation does not cover the requested civil days."
        )

    observations = []
    for index, (start, end) in enumerate(pairwise(boundaries)):
        first = (start - boundaries[0]) // HOUR
        last = (end - boundaries[0]) // HOUR
        # Index zero is the hour ending one hour after the first boundary.
        amount = fsum(hourly_amounts[first:last])
        observations.append(
            WeatherObservation(
                query.location,
                query.start_date + timedelta(days=index),
                query.variable,
                query.variable.unit,
                amount,
            )
        )
    return tuple(observations)
