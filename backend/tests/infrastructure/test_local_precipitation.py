from datetime import UTC, date, datetime
from math import nextafter
from zoneinfo import ZoneInfo

import pytest

from weather_risk_lab.application.weather_history import WeatherHistoryQuery
from weather_risk_lab.domain.weather import (
    ComparisonOperator,
    Location,
    WeatherTrigger,
    WeatherVariable,
)
from weather_risk_lab.infrastructure.local_precipitation import (
    HOUR,
    aggregate_daily_precipitation,
    civil_day_boundaries,
)


@pytest.mark.parametrize(
    ("day", "hours"),
    [(date(2024, 3, 31), 23), (date(2024, 10, 27), 25), (date(2024, 2, 29), 24)],
)
def test_synthetic_hour_counts_match_london_civil_day(day: date, hours: int) -> None:
    location = Location("London", 51.5074, -0.1278, "Europe/London")
    query = WeatherHistoryQuery(location, day, day)
    timezone = ZoneInfo(location.timezone)
    boundaries = civil_day_boundaries(query, timezone)
    assert boundaries[-1] - boundaries[0] == hours * HOUR
    synthetic_amounts = [1.0] * hours

    if hours == 25:
        # The two repeated local 01:00 hours are separate accumulation intervals.
        first_end = datetime(2024, 10, 27, 0, tzinfo=UTC)
        second_end = first_end + HOUR
        assert (
            first_end.astimezone(timezone).hour
            == second_end.astimezone(timezone).hour
            == 1
        )
        assert first_end.astimezone(timezone).fold == 0
        assert second_end.astimezone(timezone).fold == 1
        first_index = (first_end - boundaries[0]) // HOUR - 1
        synthetic_amounts[first_index : first_index + 2] = [10.0, 20.0]

    (observation,) = aggregate_daily_precipitation(query, boundaries, synthetic_amounts)

    assert observation.date == day
    assert observation.value == (hours + 28 if hours == 25 else hours)


def test_synthetic_midnight_accumulation_belongs_to_previous_day() -> None:
    location = Location("London", 51.5074, -0.1278, "Europe/London")
    query = WeatherHistoryQuery(location, date(2023, 12, 31), date(2024, 1, 1))
    boundaries = civil_day_boundaries(query, ZoneInfo(location.timezone))
    synthetic_amounts = [0.0] * 48
    synthetic_amounts[23:25] = [5.0, 7.0]

    observations = aggregate_daily_precipitation(query, boundaries, synthetic_amounts)

    assert [(item.date, item.value) for item in observations] == [
        (date(2023, 12, 31), 5.0),
        (date(2024, 1, 1), 7.0),
    ]


def test_synthetic_full_local_day_can_start_on_previous_utc_date() -> None:
    location = Location("Tokyo", 35.68, 139.69, "Asia/Tokyo")
    query = WeatherHistoryQuery(location, date(2024, 2, 29), date(2024, 2, 29))

    boundaries = civil_day_boundaries(query, ZoneInfo(location.timezone))

    assert boundaries == (
        datetime(2024, 2, 28, 15, tzinfo=UTC),
        datetime(2024, 2, 29, 15, tzinfo=UTC),
    )


@pytest.mark.parametrize(
    ("zone_name", "day", "message"),
    [
        ("America/Havana", date(2024, 11, 3), "ambiguous or nonexistent"),
        ("America/Havana", date(2024, 3, 10), "ambiguous or nonexistent"),
        ("Asia/Kathmandu", date(2024, 1, 1), "does not align"),
    ],
)
def test_rejects_unsupported_civil_boundaries(
    zone_name: str, day: date, message: str
) -> None:
    query = WeatherHistoryQuery(
        Location("Synthetic location", 0, 0, zone_name), day, day
    )

    with pytest.raises(ValueError, match=message):
        civil_day_boundaries(query, ZoneInfo(zone_name))


@pytest.mark.parametrize(
    ("first", "triggered"),
    [
        (nextafter(20.0, 0.0), False),
        (20.0, False),
        (nextafter(20.0, 21.0), True),
    ],
)
def test_synthetic_precipitation_preserves_strict_insurance_threshold(
    first: float, triggered: bool
) -> None:
    location = Location("Synthetic location", 0, 0, "UTC")
    day = date(2024, 2, 29)
    query = WeatherHistoryQuery(location, day, day)
    trigger = WeatherTrigger(query.variable, ComparisonOperator.GREATER_THAN, 20.0)
    boundaries = civil_day_boundaries(query, ZoneInfo(location.timezone))

    (observation,) = aggregate_daily_precipitation(
        query, boundaries, [first] + [0.0] * 23
    )

    assert observation.value == first
    assert trigger.is_satisfied_by(observation) is triggered


def test_synthetic_sum_uses_all_decimal_like_hourly_values() -> None:
    query = WeatherHistoryQuery(
        Location("Synthetic location", 0, 0, "UTC"), date(2024, 1, 1), date(2024, 1, 1)
    )
    boundaries = civil_day_boundaries(query, ZoneInfo("UTC"))
    hourly = [0.1] * 20 + [18.0] + [0.0] * 3

    (observation,) = aggregate_daily_precipitation(query, boundaries, hourly)

    trigger = WeatherTrigger(
        WeatherVariable.DAILY_PRECIPITATION, ComparisonOperator.GREATER_THAN, 20
    )
    assert observation.value == 20.0
    assert not trigger.is_satisfied_by(observation)


def test_aggregation_rejects_insufficient_synthetic_hours() -> None:
    query = WeatherHistoryQuery(
        Location("Synthetic location", 0, 0, "UTC"), date(2024, 1, 1), date(2024, 1, 1)
    )
    boundaries = civil_day_boundaries(query, ZoneInfo("UTC"))

    with pytest.raises(ValueError, match="does not cover"):
        aggregate_daily_precipitation(query, boundaries, [1.0] * 23)
