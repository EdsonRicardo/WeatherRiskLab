from datetime import date
from decimal import Decimal

import pytest

from weather_risk_lab.domain.payout import AnnualCoverageState
from weather_risk_lab.domain.policy import BinaryPayout, InsurancePolicy, Money
from weather_risk_lab.domain.weather import (
    ComparisonOperator,
    Location,
    WeatherObservation,
    WeatherTrigger,
    WeatherVariable,
)


@pytest.fixture
def location() -> Location:
    return Location("London, United Kingdom", 51.5074, -0.1278, "Europe/London")


@pytest.fixture
def policy(location: Location) -> InsurancePolicy:
    return InsurancePolicy(
        location=location,
        trigger=WeatherTrigger(
            WeatherVariable.DAILY_PRECIPITATION, ComparisonOperator.GREATER_THAN, 20
        ),
        payout=BinaryPayout(Money(Decimal("10000.00"), "GBP")),
        annual_limit=Money(Decimal("100000.00"), "GBP"),
        coverage_start=date(2000, 1, 1),
        coverage_end=date(2024, 12, 31),
    )


@pytest.fixture
def synthetic_observation(location: Location) -> WeatherObservation:
    return WeatherObservation(
        location, date(2024, 2, 29), WeatherVariable.DAILY_PRECIPITATION, "mm", 35
    )


@pytest.fixture
def coverage() -> AnnualCoverageState:
    return AnnualCoverageState(2024, Money(Decimal("0.00"), "GBP"))
