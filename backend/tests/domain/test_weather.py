from dataclasses import replace
from datetime import datetime
from math import inf, nan

import pytest

from weather_risk_lab.domain.policy import InsurancePolicy
from weather_risk_lab.domain.weather import Location, WeatherObservation


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("latitude", 90.01),
        ("latitude", -90.01),
        ("latitude", nan),
        ("latitude", True),
        ("longitude", 180.01),
        ("longitude", -180.01),
        ("longitude", inf),
        ("longitude", "0"),
    ],
)
def test_rejects_invalid_coordinates(
    location: Location, field: str, value: object
) -> None:
    with pytest.raises(ValueError, match="Latitude|Longitude"):
        replace(location, **{field: value})


def test_accepts_boundary_coordinates_and_another_timezone() -> None:
    location = Location("Synthetic site", -90, 180, "Pacific/Auckland")

    assert location.timezone == "Pacific/Auckland"


@pytest.mark.parametrize("field", ["name", "timezone"])
def test_rejects_blank_location_fields(location: Location, field: str) -> None:
    with pytest.raises(ValueError, match="non-empty"):
        replace(location, **{field: "  "})


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("value", -0.01, "nonnegative"),
        ("value", nan, "finite"),
        ("value", inf, "finite"),
        ("value", -inf, "finite"),
        ("value", None, "must be a number"),
        ("value", True, "must be a number"),
        ("value", "35", "must be a number"),
        ("date", datetime(2024, 2, 29, 12), "local civil date"),
        ("date", None, "local civil date"),
        ("location", None, "location"),
        ("variable", "temperature", "weather variable"),
        ("unit", "in", "unit"),
    ],
)
def test_rejects_invalid_synthetic_observation(
    synthetic_observation: WeatherObservation, field: str, value: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        replace(synthetic_observation, **{field: value})


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("threshold", -0.01, "nonnegative"),
        ("threshold", nan, "finite"),
        ("threshold", inf, "finite"),
        ("operator", "greater_than_or_equal", "comparison operator"),
        ("variable", "temperature", "weather variable"),
    ],
)
def test_rejects_invalid_triggers(
    policy: InsurancePolicy, field: str, value: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        replace(policy.trigger, **{field: value})
