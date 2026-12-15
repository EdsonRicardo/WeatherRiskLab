from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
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
    plan_civil_days,
)


@pytest.mark.parametrize(
    ("day", "hours"),
    [(date(2024, 3, 31), 23), (date(2024, 10, 27), 25), (date(2024, 2, 29), 24)],
)
def test_synthetic_hour_counts_match_london_civil_day(day: date, hours: int) -> None:
    location = Location("London", 51.5074, -0.1278, "Europe/London")
    query = WeatherHistoryQuery(location, day, day)
    timezone = ZoneInfo(location.timezone)
    plan = plan_civil_days(query, timezone)
    assert plan.hour_count == hours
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
        first_index = (first_end - plan.first_hour_end) // HOUR
        synthetic_amounts[first_index : first_index + 2] = [10.0, 20.0]

    (observation,) = aggregate_daily_precipitation(query, plan, synthetic_amounts)

    assert observation.date == day
    assert observation.value == (hours + 28 if hours == 25 else hours)


def test_synthetic_midnight_accumulation_belongs_to_previous_day() -> None:
    location = Location("London", 51.5074, -0.1278, "Europe/London")
    query = WeatherHistoryQuery(location, date(2023, 12, 31), date(2024, 1, 1))
    plan = plan_civil_days(query, ZoneInfo(location.timezone))
    synthetic_amounts = [0.0] * 48
    synthetic_amounts[23:25] = [5.0, 7.0]

    observations = aggregate_daily_precipitation(query, plan, synthetic_amounts)

    assert [(item.date, item.value) for item in observations] == [
        (date(2023, 12, 31), 5.0),
        (date(2024, 1, 1), 7.0),
    ]


def test_synthetic_full_local_day_can_start_on_previous_utc_date() -> None:
    location = Location("Tokyo", 35.68, 139.69, "Asia/Tokyo")
    query = WeatherHistoryQuery(location, date(2024, 2, 29), date(2024, 2, 29))

    plan = plan_civil_days(query, ZoneInfo(location.timezone))

    assert plan.first_hour_end == datetime(2024, 2, 28, 16, tzinfo=UTC)
    assert plan.last_hour_end == datetime(2024, 2, 29, 15, tzinfo=UTC)
    assert plan.hour_count == 24


@pytest.mark.parametrize(
    ("zone_name", "day", "message"),
    [
        ("Asia/Kathmandu", date(2024, 1, 1), "do not align"),
        ("Asia/Kolkata", date(2024, 1, 1), "do not align"),
        ("Australia/Lord_Howe", date(2024, 10, 6), "do not align"),
        ("Australia/Lord_Howe", date(2024, 4, 7), "do not align"),
        ("Pacific/Apia", date(2011, 12, 30), "2011-12-30 was skipped"),
        ("Antarctica/Casey", date(2010, 3, 5), "do not form a contiguous UTC series"),
    ],
)
def test_rejects_unsupported_civil_boundaries(
    zone_name: str, day: date, message: str
) -> None:
    query = WeatherHistoryQuery(
        Location("Synthetic location", 0, 0, zone_name), day, day
    )

    with pytest.raises(ValueError, match=message):
        plan_civil_days(query, ZoneInfo(zone_name))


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
    plan = plan_civil_days(query, ZoneInfo(location.timezone))

    (observation,) = aggregate_daily_precipitation(query, plan, [first] + [0.0] * 23)

    assert observation.value == first
    assert trigger.is_satisfied_by(observation) is triggered


def test_synthetic_sum_uses_all_decimal_like_hourly_values() -> None:
    query = WeatherHistoryQuery(
        Location("Synthetic location", 0, 0, "UTC"), date(2024, 1, 1), date(2024, 1, 1)
    )
    plan = plan_civil_days(query, ZoneInfo("UTC"))
    hourly = [0.1] * 20 + [18.0] + [0.0] * 3

    (observation,) = aggregate_daily_precipitation(query, plan, hourly)

    trigger = WeatherTrigger(
        WeatherVariable.DAILY_PRECIPITATION, ComparisonOperator.GREATER_THAN, 20
    )
    assert observation.value == 20.0
    assert not trigger.is_satisfied_by(observation)


def test_aggregation_rejects_insufficient_synthetic_hours() -> None:
    query = WeatherHistoryQuery(
        Location("Synthetic location", 0, 0, "UTC"), date(2024, 1, 1), date(2024, 1, 1)
    )
    plan = plan_civil_days(query, ZoneInfo("UTC"))

    with pytest.raises(ValueError, match="does not cover"):
        aggregate_daily_precipitation(query, plan, [1.0] * 23)


@pytest.mark.parametrize(
    ("zone", "day", "hours", "utc_beginning_hour"),
    [
        ("America/Fortaleza", date(2000, 10, 8), 23, 3),
        ("America/Fortaleza", date(2001, 10, 14), 23, 3),
        ("America/Fortaleza", date(2002, 2, 16), 25, 2),
        ("America/Sao_Paulo", date(2018, 11, 4), 23, 3),
        ("America/Sao_Paulo", date(2019, 2, 16), 25, 2),
        ("America/Havana", date(2024, 3, 10), 23, 5),
        ("America/Havana", date(2024, 11, 3), 25, 4),
        ("America/New_York", date(2024, 3, 10), 23, 5),
        ("America/New_York", date(2024, 11, 3), 25, 4),
    ],
)
def test_synthetic_transition_days_own_exact_whole_utc_hours(
    zone: str, day: date, hours: int, utc_beginning_hour: int
) -> None:
    timezone = ZoneInfo(zone)
    query = WeatherHistoryQuery(Location("Synthetic site", 0, 0, zone), day, day)
    plan = plan_civil_days(query, timezone)
    assert plan.first_hour_end == datetime(
        day.year, day.month, day.day, utc_beginning_hour + 1, tzinfo=UTC
    )
    assert plan.last_hour_end == plan.first_hour_end + (hours - 1) * HOUR
    (observation,) = aggregate_daily_precipitation(query, plan, [1.0] * hours)
    assert observation.location is query.location
    assert (observation.date, observation.value) == (day, hours)


@pytest.mark.parametrize(
    ("zone", "hours"), [("America/Fortaleza", 219169), ("Europe/London", 219168)]
)
def test_reference_ranges_have_exact_dense_coverage(zone: str, hours: int) -> None:
    query = WeatherHistoryQuery(
        Location("Reference site", 0, 0, zone), date(2000, 1, 1), date(2024, 12, 31)
    )
    plan = plan_civil_days(query, ZoneInfo(zone))
    assert len(plan.day_end_offsets) == 9132
    assert plan.hour_count == hours
    assert plan.last_hour_end == plan.first_hour_end + (hours - 1) * HOUR


def test_havana_repeated_midnight_counts_both_separate_utc_intervals() -> None:
    zone = "America/Havana"
    date_of_fold = date(2024, 11, 3)
    previous = date_of_fold - timedelta(days=1)
    query = WeatherHistoryQuery(
        Location("Synthetic site", 0, 0, zone), previous, date_of_fold
    )
    plan = plan_civil_days(query, ZoneInfo(zone))
    hours = [0.0] * plan.hour_count
    # 04:00 UTC ends the prior day. The two 00:00 hours end at 05:00 and 06:00 UTC.
    hours[23:26] = [2.0, 4.0, 8.0]
    assert [
        item.value for item in aggregate_daily_precipitation(query, plan, hours)
    ] == [2.0, 12.0]


def test_london_plan_matches_all_legacy_midnight_boundaries() -> None:
    timezone = ZoneInfo("Europe/London")
    query = WeatherHistoryQuery(
        Location("London", 51.5074, -0.1278, timezone.key),
        date(2000, 1, 1),
        date(2024, 12, 31),
    )
    plan = plan_civil_days(query, timezone)
    legacy_boundaries = [
        datetime.combine(
            query.start_date + timedelta(days=day),
            datetime.min.time(),
            timezone,
        ).astimezone(UTC)
        for day in range(len(plan.day_end_offsets) + 1)
    ]
    assert plan.first_hour_end == legacy_boundaries[0] + HOUR
    assert plan.day_end_offsets == tuple(
        (end - legacy_boundaries[0]) // HOUR for end in legacy_boundaries[1:]
    )


def test_prepared_plan_must_match_the_query_and_contain_nonempty_date_slices() -> None:
    zone = ZoneInfo("UTC")
    query = WeatherHistoryQuery(
        Location("Synthetic site", 0, 0, zone.key),
        date(2024, 2, 28),
        date(2024, 2, 29),
    )
    plan = plan_civil_days(query, zone)
    with pytest.raises(ValueError, match="must match"):
        replace(query, start_date=query.end_date, civil_day_plan=plan)
    with pytest.raises(ValueError, match="whole-hour UTC ranges"):
        replace(plan, day_end_offsets=(24, 24))
