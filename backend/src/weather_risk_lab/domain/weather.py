from dataclasses import dataclass
from datetime import date
from enum import Enum
from math import isfinite


class WeatherVariable(Enum):
    DAILY_PRECIPITATION = "daily_precipitation"

    @property
    def unit(self) -> str:
        return "mm"


class ComparisonOperator(Enum):
    GREATER_THAN = "greater_than"


def _validate_number(value: float, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")
    if isinstance(value, float) and not isfinite(value):
        raise ValueError(f"{name} must be finite.")


@dataclass(frozen=True)
class Location:
    name: str
    latitude: float
    longitude: float
    timezone: str

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Location name must be non-empty.")
        if not isinstance(self.timezone, str) or not self.timezone.strip():
            raise ValueError("Timezone identifier must be non-empty.")
        _validate_number(self.latitude, "Latitude")
        _validate_number(self.longitude, "Longitude")
        if not -90 <= self.latitude <= 90:
            raise ValueError("Latitude must be between -90 and 90 degrees.")
        if not -180 <= self.longitude <= 180:
            raise ValueError("Longitude must be between -180 and 180 degrees.")


@dataclass(frozen=True)
class WeatherObservation:
    location: Location
    date: date
    variable: WeatherVariable
    unit: str
    value: float

    def __post_init__(self) -> None:
        if not isinstance(self.location, Location):
            raise ValueError("Observation location must be a Location.")
        if type(self.date) is not date:
            raise ValueError("Observation date must be a local civil date.")
        if not isinstance(self.variable, WeatherVariable):
            raise ValueError("Unsupported observation weather variable.")
        if self.unit != self.variable.unit:
            raise ValueError("Observation unit must match the weather variable.")
        _validate_number(self.value, "Weather measurement")
        if self.value < 0:
            raise ValueError("Precipitation must be nonnegative.")


@dataclass(frozen=True)
class WeatherTrigger:
    variable: WeatherVariable
    operator: ComparisonOperator
    threshold: float

    def __post_init__(self) -> None:
        if not isinstance(self.variable, WeatherVariable):
            raise ValueError("Unsupported trigger weather variable.")
        if self.operator is not ComparisonOperator.GREATER_THAN:
            raise ValueError("Unsupported comparison operator.")
        _validate_number(self.threshold, "Trigger threshold")
        if self.threshold < 0:
            raise ValueError("Precipitation threshold must be nonnegative.")

    def is_satisfied_by(self, observation: WeatherObservation) -> bool:
        if not isinstance(observation, WeatherObservation):
            raise ValueError("A valid weather observation is required.")
        if observation.variable is not self.variable:
            raise ValueError("Observation and trigger use different weather variables.")
        return observation.value > self.threshold
