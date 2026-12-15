from datetime import date
from decimal import Decimal
from re import fullmatch
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

from weather_risk_lab.domain.policy import Money
from weather_risk_lab.domain.weather import Location


def _civil_date(value: object) -> date:
    if not isinstance(value, str) or not fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
    ):
        raise ValueError("Use a local civil date in YYYY-MM-DD format.")
    return date.fromisoformat(value)


CivilDate = Annotated[date, BeforeValidator(_civil_date)]
LocationName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
TimezoneName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
]
WeatherVariableName = Literal["daily_precipitation"]
DecimalString = Annotated[
    str,
    Field(
        pattern=r"^[0-9]+(\.[0-9]+)?$",
        description="Fixed-point decimal string.",
        examples=["0.4", "33.33333333333333333333333333333333"],
    ),
]
ExactGbpString = Annotated[
    str,
    Field(
        pattern=r"^[0-9]+\.[0-9]{2}$",
        description="Exact amount in GBP with two decimal places.",
        examples=["30000.00"],
    ),
]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LocationRequest(RequestModel):
    name: LocationName
    latitude: Annotated[float, Field(strict=True, ge=-90, le=90, allow_inf_nan=False)]
    longitude: Annotated[
        float, Field(strict=True, ge=-180, le=180, allow_inf_nan=False)
    ]
    timezone: TimezoneName

    def to_domain(self) -> Location:
        return Location(self.name, self.latitude, self.longitude, self.timezone)


class LocationResponse(BaseModel):
    name: str
    latitude: float
    longitude: float
    timezone: str

    @classmethod
    def from_domain(cls, location: Location) -> "LocationResponse":
        return cls.model_validate(location, from_attributes=True)


class ExactMoneyResponse(BaseModel):
    amount: ExactGbpString
    currency: Literal["GBP"]

    @classmethod
    def from_domain(cls, money: Money) -> "ExactMoneyResponse":
        # Money guarantees whole pence, so formatting only pads the fixed-point string.
        return cls(
            amount=format(money.amount.copy_abs(), ".2f"), currency=money.currency
        )


class EstimatedMoneyResponse(BaseModel):
    amount: DecimalString
    currency: Literal["GBP"]


def decimal_text(amount: Decimal) -> str:
    return format(amount.copy_abs() if amount.is_zero() else amount, "f")
