from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from weather_risk_lab.application.geocoding import GeocodingMatch

from .common import LocationResponse, RequestModel

CountryCode = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]


class LocationSearchParams(RequestModel):
    q: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)
    ]
    limit: Annotated[int, Field(ge=1, le=20)] = 10
    country_code: CountryCode | None = None


class LocationMatchResponse(BaseModel):
    location: LocationResponse
    provider_location_id: int
    country: str | None
    country_code: CountryCode | None
    admin1: str | None
    admin2: str | None
    admin3: str | None
    admin4: str | None

    @classmethod
    def from_match(cls, match: GeocodingMatch) -> "LocationMatchResponse":
        return cls.model_validate(match, from_attributes=True)


class LocationSearchResponse(BaseModel):
    provider: Literal["open-meteo"] = "open-meteo"
    results: list[LocationMatchResponse]
