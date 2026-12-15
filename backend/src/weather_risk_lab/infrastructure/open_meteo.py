import asyncio
import zoneinfo
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, time, timedelta
from email.utils import parsedate_to_datetime
from importlib.util import find_spec
from math import isfinite
from pathlib import Path

import httpx

from weather_risk_lab.application.weather_history import (
    WeatherHistory,
    WeatherHistoryQuery,
    WeatherProviderError,
    WeatherSource,
)

from .local_precipitation import (
    HOUR,
    aggregate_daily_precipitation,
    civil_day_boundaries,
)

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
MODEL = "era5"
VARIABLE = "precipitation"
REQUEST_TIMEZONE = "GMT"
TIME_FORMAT = "iso8601"
CELL_SELECTION = "land"
FIRST_DATA_DATE = date(1940, 1, 1)
CHUNK_DAYS = 366
TIMEOUT = httpx.Timeout(connect=5, read=30, write=5, pool=5)
UTC_TIMEZONES = {"GMT", "UTC", "Etc/GMT", "Etc/UTC"}


class OpenMeteoWeatherProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._client = client
        self._sleep = sleep

    async def fetch_history(self, query: WeatherHistoryQuery) -> WeatherHistory:
        try:
            timezone = zoneinfo.ZoneInfo(query.location.timezone)
        except (zoneinfo.ZoneInfoNotFoundError, ValueError) as error:
            if not zoneinfo.TZPATH and find_spec("tzdata") is None:
                raise ValueError(
                    "Install the project dependencies to provide IANA timezone data."
                ) from error
            raise ValueError(
                f"Unknown IANA timezone: {query.location.timezone!r}."
            ) from error

        boundaries = civil_day_boundaries(query, timezone)
        first_hour_end = boundaries[0] + HOUR
        last_hour_end = boundaries[-1]
        first_utc_date = first_hour_end.date()
        if first_utc_date < FIRST_DATA_DATE:
            raise ValueError(
                "ERA5 archive requests must begin on or after 1940-01-01 UTC."
            )
        utc_day_count = (last_hour_end.date() - first_utc_date).days + 1
        amounts = []
        sources = []

        for offset in range(0, utc_day_count, CHUNK_DAYS):
            start_date = first_utc_date + timedelta(days=offset)
            days = min(CHUNK_DAYS, utc_day_count - offset)
            end_date = start_date + timedelta(days=days - 1)
            params = {
                "latitude": query.location.latitude,
                "longitude": query.location.longitude,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "models": MODEL,
                "hourly": VARIABLE,
                "precipitation_unit": query.variable.unit,
                "cell_selection": CELL_SELECTION,
                "timezone": REQUEST_TIMEZONE,
                "timeformat": TIME_FORMAT,
            }
            response = await self._request(params)
            payload = _read_payload(response)
            source = _read_source(payload, start_date, end_date, query.variable.unit)
            if sources and _grid_metadata(source) != _grid_metadata(sources[0]):
                raise WeatherProviderError(
                    "Open-Meteo grid metadata changed between chunks."
                )

            chunk_start = datetime.combine(start_date, time.min, tzinfo=UTC)
            chunk_values = _read_hours(payload, chunk_start, days * 24)
            first = max(0, (first_hour_end - chunk_start) // HOUR)
            last = (last_hour_end - chunk_start) // HOUR + 1
            amounts.extend(chunk_values[first:last])
            sources.append(source)

        try:
            observations = aggregate_daily_precipitation(query, boundaries, amounts)
        except (ValueError, OverflowError) as error:
            raise WeatherProviderError(
                f"Cannot aggregate Open-Meteo data: {error}"
            ) from error
        return WeatherHistory(
            query=query,
            observations=observations,
            sources=tuple(sources),
            aggregation_method="local_civil_day_from_utc_hour_ending_precipitation",
            hourly_observation_count=len(amounts),
            timezone_database_version=_timezone_database_version(timezone),
        )

    async def _request(self, params: dict[str, float | str]) -> httpx.Response:
        for attempt in range(2):
            try:
                response = await self._client.get(
                    ARCHIVE_URL, params=params, timeout=TIMEOUT, follow_redirects=False
                )
            except (httpx.ConnectError, httpx.TimeoutException) as error:
                if attempt == 0:
                    await self._sleep(1)
                    continue
                raise WeatherProviderError(
                    f"Open-Meteo request failed ({type(error).__name__}): {error}"
                ) from error
            except httpx.RequestError as error:
                raise WeatherProviderError(
                    f"Open-Meteo request failed ({type(error).__name__}): {error}"
                ) from error

            if response.is_success:
                return response
            delay = _retry_delay(response) if attempt == 0 else None
            if delay is not None:
                await self._sleep(delay)
                continue
            raise _http_error(response)

        raise AssertionError("Each final request attempt must return or raise.")


def _retry_delay(response: httpx.Response) -> float | None:
    if response.status_code == 500:
        return 1
    if response.status_code != 503:
        return None

    header = response.headers.get("Retry-After", "").strip()
    if header.isascii() and header.isdecimal():
        # Avoid converting unbounded header values into integers.
        seconds = header.lstrip("0") or "0"
        return float(seconds) if seconds in {"0", "1", "2"} else None
    if header:
        try:
            retry_at = parsedate_to_datetime(header)
            if retry_at.tzinfo is not None:
                delay = max(0, (retry_at - datetime.now(UTC)).total_seconds())
                return delay if delay <= 2 else None
        except (TypeError, ValueError, OverflowError):
            pass
    return 1


def _http_error(response: httpx.Response) -> WeatherProviderError:
    reason = ""
    try:
        payload = response.json()
        if isinstance(payload, dict) and isinstance(payload.get("reason"), str):
            reason = f" ({payload['reason']})"
    except ValueError:
        pass
    return WeatherProviderError(
        f"Open-Meteo returned HTTP {response.status_code}{reason}.",
        status_code=response.status_code,
        retry_after=response.headers.get("Retry-After"),
    )


def _read_payload(response: httpx.Response) -> dict[str, object]:
    try:
        payload = response.json()
    except ValueError as error:
        raise WeatherProviderError("Open-Meteo returned invalid JSON.") from error
    if not isinstance(payload, dict):
        raise WeatherProviderError(
            "Open-Meteo must return a JSON object for one location."
        )
    if payload.get("error") is True:
        reason = payload.get("reason")
        details = f": {reason}" if isinstance(reason, str) else ""
        raise WeatherProviderError(f"Open-Meteo reported an error{details}.")
    if "error" in payload and payload["error"] is not False:
        raise WeatherProviderError("Invalid Open-Meteo error flag.")
    return payload


def _finite_number(value: object, field: str) -> float:
    if type(value) not in (int, float):
        raise WeatherProviderError(f"{field} must be a number.")
    try:
        number = float(value)
    except OverflowError as error:
        raise WeatherProviderError(f"{field} must be finite.") from error
    if not isfinite(number):
        raise WeatherProviderError(f"{field} must be finite.")
    return number


def _read_source(
    payload: dict[str, object], start_date: date, end_date: date, unit: str
) -> WeatherSource:
    latitude = _finite_number(payload.get("latitude"), "Grid latitude")
    longitude = _finite_number(payload.get("longitude"), "Grid longitude")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise WeatherProviderError("Open-Meteo grid coordinates are out of bounds.")

    timezone = payload.get("timezone")
    offset = payload.get("utc_offset_seconds")
    if not isinstance(timezone, str) or timezone not in UTC_TIMEZONES:
        raise WeatherProviderError("Open-Meteo response timezone must be UTC.")
    if type(offset) is not int or offset != 0:
        raise WeatherProviderError("Open-Meteo UTC offset must be zero seconds.")

    units = payload.get("hourly_units")
    if not isinstance(units, dict) or units.get(VARIABLE) != unit:
        raise WeatherProviderError(
            f"Open-Meteo hourly precipitation unit must be {unit}."
        )
    if units.get("time") != TIME_FORMAT:
        raise WeatherProviderError("Open-Meteo hourly time unit must be ISO 8601.")

    model = payload.get("model")
    if model is not None and model != MODEL:
        raise WeatherProviderError("Open-Meteo confirmed a model other than ERA5.")
    abbreviation = payload.get("timezone_abbreviation")
    if abbreviation is not None and (
        not isinstance(abbreviation, str) or not abbreviation
    ):
        raise WeatherProviderError("Invalid Open-Meteo timezone abbreviation.")
    elevation = payload.get("elevation")

    return WeatherSource(
        provider="Open-Meteo",
        endpoint=ARCHIVE_URL,
        requested_model=MODEL,
        confirmed_model=model,
        requested_variable=VARIABLE,
        confirmed_unit=units[VARIABLE],
        requested_cell_selection=CELL_SELECTION,
        requested_timezone=REQUEST_TIMEZONE,
        requested_time_format=TIME_FORMAT,
        utc_start_date=start_date,
        utc_end_date=end_date,
        grid_latitude=latitude,
        grid_longitude=longitude,
        response_timezone=timezone,
        utc_offset_seconds=offset,
        timezone_abbreviation=abbreviation,
        elevation_m=None
        if elevation is None
        else _finite_number(elevation, "Grid elevation"),
        retrieved_at=datetime.now(UTC),
    )


def _grid_metadata(source: WeatherSource) -> tuple[object, ...]:
    return (
        source.grid_latitude,
        source.grid_longitude,
        source.elevation_m,
        source.response_timezone,
        source.utc_offset_seconds,
        source.timezone_abbreviation,
        source.confirmed_model,
        source.confirmed_unit,
    )


def _read_hours(
    payload: dict[str, object], chunk_start: datetime, hour_count: int
) -> list[float]:
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise WeatherProviderError("Missing Open-Meteo hourly data object.")
    timestamps = hourly.get("time")
    readings = hourly.get(VARIABLE)
    if not isinstance(timestamps, list) or not isinstance(readings, list):
        raise WeatherProviderError(
            "Open-Meteo hourly time and precipitation must be arrays."
        )
    if len(timestamps) != len(readings) or len(timestamps) != hour_count:
        raise WeatherProviderError("Open-Meteo returned an incomplete hourly series.")

    amounts = []
    expected = chunk_start
    for timestamp, reading in zip(timestamps, readings, strict=True):
        if not isinstance(timestamp, str) or "T" not in timestamp:
            raise WeatherProviderError(
                "Open-Meteo timestamp must be an ISO 8601 date and time."
            )
        try:
            hour = datetime.fromisoformat(timestamp)
        except ValueError as error:
            raise WeatherProviderError(
                f"Invalid Open-Meteo timestamp: {timestamp!r}."
            ) from error
        if hour.tzinfo is not None and hour.utcoffset() != timedelta(0):
            raise WeatherProviderError("Open-Meteo returned a timestamp outside UTC.")
        if hour.replace(tzinfo=UTC) != expected:
            raise WeatherProviderError(
                f"Expected UTC hour {expected.isoformat()}, got {timestamp!r}."
            )
        amount = _finite_number(reading, f"Precipitation at {timestamp}")
        if amount < 0:
            raise WeatherProviderError(
                f"Precipitation at {timestamp} must be nonnegative."
            )
        amounts.append(amount)
        expected += HOUR
    return amounts


def _timezone_database_version(timezone: zoneinfo.ZoneInfo) -> str | None:
    for directory in map(Path, zoneinfo.TZPATH):
        try:
            if not (directory / timezone.key).is_file():
                continue
            with (directory / "tzdata.zi").open(encoding="utf-8") as metadata:
                fields = metadata.readline().split()
            return (
                fields[2]
                if fields[:2] == ["#", "version"] and len(fields) > 2
                else None
            )
        except (OSError, UnicodeError):
            return None

    from tzdata import IANA_VERSION

    return IANA_VERSION
