from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from math import fsum
from zoneinfo import ZoneInfo

from weather_risk_lab.application._worker import run_sync
from weather_risk_lab.application.weather_history import (
    CivilDayPlan,
    WeatherHistoryInputError,
    WeatherHistoryQuery,
)
from weather_risk_lab.domain.weather import WeatherObservation

HOUR = timedelta(hours=1)
LAST_TICK = HOUR - timedelta(microseconds=1)
DAY = timedelta(days=1)


async def prepare_civil_days(
    query: WeatherHistoryQuery, timezone: ZoneInfo
) -> CivilDayPlan:
    if query.civil_day_plan is not None:
        return query.civil_day_plan
    return await run_sync(plan_civil_days, query, timezone)


def plan_civil_days(query: WeatherHistoryQuery, timezone: ZoneInfo) -> CivilDayPlan:
    """Find the contiguous range of UTC hours owned by each requested civil day."""
    if timezone.key != query.location.timezone:
        raise ValueError("The timezone must match the weather history query.")

    # Every IANA UTC offset has magnitude smaller than 24 hours. Search the
    # padded range to catch both occurrences of a date that temporarily ends.
    try:
        hour = datetime.combine(query.start_date, time.min, tzinfo=UTC) - DAY
        stop = datetime.combine(query.end_date, time.min, tzinfo=UTC) + 2 * DAY
        return _scan_hours(query, timezone, hour, stop)
    except OverflowError as error:
        raise WeatherHistoryInputError(
            "Coverage dates exceed the supported calendar."
        ) from error


def _scan_hours(
    query: WeatherHistoryQuery, timezone: ZoneInfo, hour: datetime, stop: datetime
) -> CivilDayPlan:
    first_hour_end = None
    current_day = None
    next_expected_hour = None
    day_end_offsets = []
    hour_count = 0
    while hour < stop:
        local_start = hour.astimezone(timezone)
        local_end = (hour + LAST_TICK).astimezone(timezone)
        day = local_start.date()
        end_day = local_end.date()
        if (
            query.start_date <= day <= query.end_date
            or query.start_date <= end_day <= query.end_date
        ):
            # A timestamp labels the preceding hour. Exclude the right endpoint
            # when resolving ownership so a boundary hour belongs to the old day.
            if (
                day != end_day
                or local_start.minute
                or local_start.second
                or local_start.utcoffset() != local_end.utcoffset()
            ):
                raise WeatherHistoryInputError(
                    f"Local dates near {day} in {timezone.key} do not align with UTC "
                    "hourly precipitation. Choose a period or location "
                    "with whole-hour boundaries."
                )
            if first_hour_end is None:
                first_hour_end = hour + HOUR
                _require_expected_date(day, query.start_date)
            elif hour != next_expected_hour:
                raise WeatherHistoryInputError(
                    f"Local civil dates near {day} do not form a contiguous UTC series."
                )
            if current_day is not None and day != current_day:
                _require_expected_date(day, current_day + DAY)
                day_end_offsets.append(hour_count)
            current_day = day
            hour_count += 1
            next_expected_hour = hour + HOUR
        hour += HOUR

    if first_hour_end is None or current_day is None:
        raise _skipped_date(query.start_date)
    if current_day < query.end_date:
        raise _skipped_date(current_day + DAY)
    day_end_offsets.append(hour_count)
    return CivilDayPlan(
        timezone=query.location.timezone,
        start_date=query.start_date,
        end_date=query.end_date,
        first_hour_end=first_hour_end,
        day_end_offsets=tuple(day_end_offsets),
    )


def _skipped_date(day: date) -> WeatherHistoryInputError:
    return WeatherHistoryInputError(
        f"Local civil date {day} was skipped. Choose a period that excludes it."
    )


def _require_expected_date(day: date, expected: date) -> None:
    if day > expected:
        raise _skipped_date(expected)
    if day < expected:
        raise WeatherHistoryInputError(
            f"Local civil dates near {day} do not form a contiguous UTC series."
        )


def aggregate_daily_precipitation(
    query: WeatherHistoryQuery,
    plan: CivilDayPlan,
    hourly_amounts: Sequence[float],
) -> tuple[WeatherObservation, ...]:
    """Sum validated hour-ending readings in the plan's consecutive day slices."""
    if not plan.matches(query):
        raise ValueError("The civil-day plan must match the weather history query.")
    if len(hourly_amounts) != plan.hour_count:
        raise ValueError(
            "Hourly precipitation does not cover the requested civil days."
        )

    observations = []
    first = 0
    for index, last in enumerate(plan.day_end_offsets):
        observations.append(
            WeatherObservation(
                query.location,
                query.start_date + timedelta(days=index),
                query.variable,
                query.variable.unit,
                fsum(hourly_amounts[first:last]),
            )
        )
        first = last
    return tuple(observations)
