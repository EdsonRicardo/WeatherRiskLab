from dataclasses import dataclass
from typing import Protocol

from weather_risk_lab.domain.weather import Location


@dataclass(frozen=True)
class GeocodingQuery:
    term: str
    limit: int = 10
    country_code: str | None = None


@dataclass(frozen=True)
class GeocodingMatch:
    location: Location
    provider_location_id: int
    country: str | None = None
    country_code: str | None = None
    admin1: str | None = None
    admin2: str | None = None
    admin3: str | None = None
    admin4: str | None = None


class GeocodingProvider(Protocol):
    async def search(self, query: GeocodingQuery) -> tuple[GeocodingMatch, ...]: ...
