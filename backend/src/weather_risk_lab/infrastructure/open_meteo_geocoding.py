import asyncio
from collections.abc import Awaitable, Callable
from math import isfinite
from re import fullmatch
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from weather_risk_lab.application.geocoding import GeocodingMatch, GeocodingQuery
from weather_risk_lab.application.provider_errors import ProviderError
from weather_risk_lab.domain.weather import Location

from .open_meteo_http import OpenMeteoHttp

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
TIMEOUT = httpx.Timeout(connect=2, read=4, write=2, pool=2)


class GeocodingProviderError(ProviderError):
    pass


class OpenMeteoGeocodingProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._http = OpenMeteoHttp(client, TIMEOUT, sleep=sleep)

    async def search(self, query: GeocodingQuery) -> tuple[GeocodingMatch, ...]:
        params = {
            "name": query.term,
            "count": str(query.limit),
            "language": "en",
            "format": "json",
        }
        if query.country_code is not None:
            params["countryCode"] = query.country_code

        response = await self._http.get(GEOCODING_URL, params, GeocodingProviderError)
        try:
            payload = response.json()
        except ValueError as error:
            raise GeocodingProviderError(
                "Open-Meteo geocoding returned invalid JSON."
            ) from error
        if not isinstance(payload, dict) or payload.get("error", False) is not False:
            raise GeocodingProviderError(
                "Open-Meteo geocoding returned an invalid success envelope."
            )

        if "results" not in payload:
            # The provider omits the array from its timed, successful no-match response.
            elapsed = payload.get("generationtime_ms")
            if (
                payload.keys() <= {"generationtime_ms", "error"}
                and _number(elapsed)
                and elapsed >= 0
            ):
                return ()
            raise GeocodingProviderError("Missing Open-Meteo geocoding results.")
        results = payload["results"]
        if not isinstance(results, list) or len(results) > query.limit:
            raise GeocodingProviderError("Invalid Open-Meteo geocoding result count.")
        return tuple(_match(item) for item in results)


def _number(value: object) -> bool:
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def _optional_text(item: dict, field: str) -> str | None:
    value = item.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise GeocodingProviderError(f"Invalid geocoding {field}.")
    return value.strip() or None


def _match(item: object) -> GeocodingMatch:
    if not isinstance(item, dict):
        raise GeocodingProviderError("Invalid geocoding location.")
    name = _optional_text(item, "name")
    timezone = _optional_text(item, "timezone")
    latitude = item.get("latitude")
    longitude = item.get("longitude")
    identifier = item.get("id")
    if (
        not name
        or not timezone
        or not _number(latitude)
        or not _number(longitude)
        or type(identifier) is not int
        or identifier <= 0
    ):
        raise GeocodingProviderError("Missing or invalid geocoding location fields.")
    try:
        ZoneInfo(timezone)
        location = Location(name, latitude, longitude, timezone)
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise GeocodingProviderError(
            "Invalid geocoding coordinates or IANA timezone."
        ) from error

    country_code = _optional_text(item, "country_code")
    if country_code is not None and not fullmatch("[A-Z]{2}", country_code):
        raise GeocodingProviderError("Invalid geocoding country code.")
    return GeocodingMatch(
        location=location,
        provider_location_id=identifier,
        country=_optional_text(item, "country"),
        country_code=country_code,
        admin1=_optional_text(item, "admin1"),
        admin2=_optional_text(item, "admin2"),
        admin3=_optional_text(item, "admin3"),
        admin4=_optional_text(item, "admin4"),
    )
