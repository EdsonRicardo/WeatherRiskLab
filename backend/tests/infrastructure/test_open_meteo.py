import asyncio
import json
import sys
import zoneinfo
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from math import fsum
from pathlib import Path
from types import ModuleType

import httpx
import pytest

from weather_risk_lab.application.weather_history import (
    WeatherHistory,
    WeatherHistoryQuery,
    WeatherProviderError,
)
from weather_risk_lab.domain.weather import Location
from weather_risk_lab.infrastructure import open_meteo
from weather_risk_lab.infrastructure.open_meteo import OpenMeteoWeatherProvider


@pytest.fixture
def query() -> WeatherHistoryQuery:
    return WeatherHistoryQuery(
        Location("Requested location", 51.5074, -0.1278, "Europe/London"),
        date(2024, 2, 29),
        date(2024, 2, 29),
    )


def synthetic_response_data(request: httpx.Request) -> dict:
    params = request.url.params
    start = date.fromisoformat(params["start_date"])
    end = date.fromisoformat(params["end_date"])
    midnight = datetime.combine(start, time.min)
    hours = ((end - start).days + 1) * 24
    return {
        "latitude": 51.5,
        "longitude": -0.25,
        "elevation": 41.0,
        "timezone": "GMT",
        "timezone_abbreviation": "GMT",
        "utc_offset_seconds": 0,
        "hourly_units": {"time": "iso8601", "precipitation": "mm"},
        "hourly": {
            "time": [
                (midnight + timedelta(hours=hour)).isoformat(timespec="minutes")
                for hour in range(hours)
            ],
            "precipitation": [1.0] * hours,
        },
    }


def fetch(
    query: WeatherHistoryQuery,
    handler,
    delays: list[float] | None = None,
) -> WeatherHistory:
    async def sleep(seconds: float) -> None:
        assert delays is not None, "Unexpected retry"
        delays.append(seconds)

    async def run() -> WeatherHistory:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await OpenMeteoWeatherProvider(client, sleep=sleep).fetch_history(
                query
            )
            assert not client.is_closed
            return result

    return asyncio.run(run())


def test_normalizes_synthetic_response_and_preserves_requested_location(
    query: WeatherHistoryQuery,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert str(request.url.copy_with(query=None)) == open_meteo.ARCHIVE_URL
        assert dict(request.url.params) == {
            "latitude": "51.5074",
            "longitude": "-0.1278",
            "start_date": "2024-02-29",
            "end_date": "2024-03-01",
            "models": "era5",
            "hourly": "precipitation",
            "precipitation_unit": "mm",
            "cell_selection": "land",
            "timezone": "GMT",
            "timeformat": "iso8601",
        }
        assert request.extensions["timeout"] == {
            "connect": 5,
            "read": 30,
            "write": 5,
            "pool": 5,
        }
        data = synthetic_response_data(request)
        # These hours end outside the requested civil day.
        data["hourly"]["precipitation"][0] = 99
        data["hourly"]["precipitation"][25] = 99
        return httpx.Response(200, json=data)

    history = fetch(query, handler)
    (observation,) = history.observations
    (source,) = history.sources
    assert observation.location is query.location
    assert observation.date == query.start_date
    assert observation.variable is query.variable
    assert observation.value == 24.0
    assert observation.unit == "mm"
    assert history.hourly_observation_count == 24
    assert history.query == query
    assert (source.grid_latitude, source.grid_longitude) == (51.5, -0.25)
    assert source.requested_model == "era5"
    assert source.confirmed_model is None
    assert source.requested_timezone == source.response_timezone == "GMT"
    assert source.utc_offset_seconds == 0
    assert source.retrieved_at.tzinfo is UTC


def test_complete_synthetic_london_reference_history(
    query: WeatherHistoryQuery,
) -> None:
    query = replace(query, start_date=date(2000, 1, 1), end_date=date(2024, 12, 31))

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=synthetic_response_data(request))

    result = fetch(query, handler)
    assert len(result.observations) == 9132
    assert result.hourly_observation_count == 219168
    assert fsum(observation.value for observation in result.observations) == 219168
    assert all(
        observation.location is query.location for observation in result.observations
    )
    assert [observation.date for observation in result.observations] == [
        query.start_date + timedelta(days=index) for index in range(9132)
    ]
    assert result.sources[0].utc_start_date == date(2000, 1, 1)
    assert result.sources[-1].utc_end_date == date(2025, 1, 1)
    assert len(result.sources) == 25
    for previous, current in zip(result.sources, result.sources[1:], strict=False):
        assert (previous.utc_end_date - previous.utc_start_date).days + 1 == 366
        assert previous.utc_end_date + timedelta(days=1) == current.utc_start_date


def test_synthetic_utc_chunk_seam_preserves_midnight_and_eastward_offset(
    query: WeatherHistoryQuery, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(open_meteo, "CHUNK_DAYS", 1)
    query = replace(
        query,
        location=Location("Tokyo", 35.68, 139.69, "Asia/Tokyo"),
        end_date=date(2024, 3, 1),
    )

    def handler(request: httpx.Request) -> httpx.Response:
        data = synthetic_response_data(request)
        data["model"] = "era5"
        if request.url.params["start_date"] == "2024-02-29":
            data["hourly"]["precipitation"][0] = 10
            data["hourly"]["precipitation"][15] = 20
            data["hourly"]["precipitation"][16] = 30
        return httpx.Response(200, json=data)

    result = fetch(query, handler)

    assert result.hourly_observation_count == 48
    assert [observation.value for observation in result.observations] == [52.0, 53.0]
    assert [source.utc_start_date for source in result.sources] == [
        date(2024, 2, 28),
        date(2024, 2, 29),
        date(2024, 3, 1),
    ]
    assert all(source.confirmed_model == "era5" for source in result.sources)


@pytest.mark.parametrize(
    ("field", "values"),
    [("latitude", 51.75), ("timezone", "UTC"), ("elevation", 42.0), ("model", "era5")],
)
def test_rejects_inconsistent_synthetic_metadata_across_chunks(
    query: WeatherHistoryQuery,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    values: object,
) -> None:
    monkeypatch.setattr(open_meteo, "CHUNK_DAYS", 1)
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        data = synthetic_response_data(request)
        if len(requests) == 2:
            data[field] = values
        return httpx.Response(200, json=data)

    with pytest.raises(WeatherProviderError, match="metadata changed"):
        fetch(query, handler)
    assert len(requests) == 2


def test_failure_in_later_chunk_rejects_entire_history(
    query: WeatherHistoryQuery, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(open_meteo, "CHUNK_DAYS", 1)
    requests = []
    delays = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.params["start_date"])
        if len(requests) == 1:
            return httpx.Response(200, json=synthetic_response_data(request))
        return httpx.Response(
            503, json={"error": True, "reason": "Later chunk unavailable"}
        )

    with pytest.raises(WeatherProviderError, match="Later chunk unavailable"):
        fetch(query, handler, delays)
    assert delays == [1]
    assert requests == ["2024-02-29", "2024-03-01", "2024-03-01"]


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("latitude", None, "must be a number"),
        ("longitude", 181, "out of bounds"),
        ("utc_offset_seconds", 3600, "offset must be zero"),
        ("utc_offset_seconds", False, "offset must be zero"),
        ("timezone", "Europe/London", "timezone must be UTC"),
        ("model", "era5_land", "other than ERA5"),
        ("hourly_units", None, "unit must be mm"),
        (
            "hourly_units",
            {"time": "iso8601", "precipitation": "inch"},
            "unit must be mm",
        ),
        ("hourly_units", {"time": "unixtime", "precipitation": "mm"}, "ISO 8601"),
        ("hourly", [], "hourly data object"),
        ("hourly", {}, "must be arrays"),
        ("error", True, "reported an error"),
        ("error", "true", "Invalid Open-Meteo error flag"),
    ],
)
def test_rejects_malformed_synthetic_response_fields(
    query: WeatherHistoryQuery, field: str, value: object, message: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        data = synthetic_response_data(request)
        data[field] = value
        return httpx.Response(200, json=data)

    with pytest.raises(WeatherProviderError, match=message):
        fetch(query, handler)


@pytest.mark.parametrize(
    "reading",
    [None, False, "0", [], -1, float("nan"), float("inf"), float("-inf"), 10**400],
)
def test_rejects_invalid_synthetic_measurements(
    query: WeatherHistoryQuery, reading: object
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        data = synthetic_response_data(request)
        data["hourly"]["precipitation"][1] = reading
        return httpx.Response(200, content=json.dumps(data))

    with pytest.raises(WeatherProviderError, match="Precipitation at"):
        fetch(query, handler)


@pytest.mark.parametrize(
    ("timestamp", "message"),
    [
        ("2024-02-30T01:00", "Invalid Open-Meteo timestamp"),
        ("2024-02-29", "ISO 8601"),
        (None, "ISO 8601"),
        ("2024-02-29T01:00+01:00", "outside UTC"),
        ("2024-02-29T00:00", "Expected UTC hour"),
        ("2024-02-29T03:00", "Expected UTC hour"),
        ("2024-02-28T01:00", "Expected UTC hour"),
    ],
)
def test_rejects_invalid_duplicate_unordered_or_unexpected_synthetic_hours(
    query: WeatherHistoryQuery, timestamp: object, message: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        data = synthetic_response_data(request)
        data["hourly"]["time"][1] = timestamp
        return httpx.Response(200, json=data)

    with pytest.raises(WeatherProviderError, match=message):
        fetch(query, handler)


@pytest.mark.parametrize(
    "mutation", ["missing_measurement", "missing_hour", "empty", "extra"]
)
def test_rejects_wrong_number_of_synthetic_hours(
    query: WeatherHistoryQuery, mutation: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        data = synthetic_response_data(request)
        hourly = data["hourly"]
        if mutation == "missing_measurement":
            hourly["precipitation"].pop()
        elif mutation == "missing_hour":
            hourly["time"].pop(1)
            hourly["precipitation"].pop(1)
        elif mutation == "empty":
            hourly.update(time=[], precipitation=[])
        else:
            hourly["time"].append("2024-03-02T00:00")
            hourly["precipitation"].append(0)
        return httpx.Response(200, json=data)

    with pytest.raises(WeatherProviderError, match="incomplete hourly series"):
        fetch(query, handler)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("[", "invalid JSON"),
        ("[]", "must return a JSON object"),
        ('{"error":true,"reason":"invalid coordinates"}', "invalid coordinates"),
    ],
)
def test_reports_invalid_json_or_error_envelope_without_retry(
    query: WeatherHistoryQuery, content: str, message: str
) -> None:
    with pytest.raises(WeatherProviderError, match=message):
        fetch(query, lambda _: httpx.Response(200, content=content))


@pytest.mark.parametrize(
    ("status", "retry_after"),
    [(400, None), (429, "120"), (503, "3"), (503, "Fri, 01 Jan 9999 00:00:00 GMT")],
)
def test_reports_provider_details_when_retry_is_not_eligible(
    query: WeatherHistoryQuery, status: int, retry_after: str | None
) -> None:
    headers = {"Retry-After": retry_after} if retry_after is not None else {}

    with pytest.raises(WeatherProviderError, match="provider details") as failure:
        fetch(
            query,
            lambda _: httpx.Response(
                status,
                headers=headers,
                json={"error": True, "reason": "provider details"},
            ),
        )

    assert failure.value.status_code == status
    assert failure.value.retry_after == retry_after


@pytest.mark.parametrize(
    ("status", "retry_after", "expected_delay"),
    [
        (500, None, 1),
        (503, None, 1),
        (503, "malformed", 1),
        (503, "2", 2),
        (503, "Sat, 01 Jan 2000 00:00:00 GMT", 0),
    ],
)
def test_retries_transient_http_response_once(
    query: WeatherHistoryQuery,
    status: int,
    retry_after: str | None,
    expected_delay: float,
) -> None:
    headers = {"Retry-After": retry_after} if retry_after is not None else {}
    delays = []

    def handler(request: httpx.Request) -> httpx.Response:
        if not delays:
            return httpx.Response(status, headers=headers)
        return httpx.Response(200, json=synthetic_response_data(request))

    assert fetch(query, handler, delays).hourly_observation_count == 24
    assert delays == [expected_delay]


@pytest.mark.parametrize(
    "error_type", [httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout]
)
def test_retries_transient_transport_failure_at_most_once(
    query: WeatherHistoryQuery, error_type: type[httpx.RequestError]
) -> None:
    delays = []
    attempts = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        raise error_type("synthetic transport failure", request=request)

    with pytest.raises(WeatherProviderError, match="synthetic transport failure"):
        fetch(query, handler, delays)
    assert len(attempts) == 2
    assert delays == [1]


def test_does_not_retry_other_request_errors(query: WeatherHistoryQuery) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.RemoteProtocolError("synthetic protocol error", request=request)

    with pytest.raises(WeatherProviderError, match="synthetic protocol error"):
        fetch(query, handler)


def test_async_cancellation_propagates(query: WeatherHistoryQuery) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        fetch(query, handler)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"start_date": datetime(2024, 2, 29)}, "local civil dates"),
        ({"start_date": date(2024, 3, 1)}, "on or before"),
        ({"variable": "wind_speed"}, "Unsupported weather history variable"),
    ],
)
def test_rejects_invalid_query(
    query: WeatherHistoryQuery, changes: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        replace(query, **changes)


def test_invalid_timezone_is_rejected_before_http(query: WeatherHistoryQuery) -> None:
    query = replace(query, location=replace(query.location, timezone="Invalid/London"))

    def handler(_: httpx.Request) -> httpx.Response:
        pytest.fail("Invalid timezone must be rejected before HTTP.")

    with pytest.raises(ValueError, match="Unknown IANA timezone"):
        fetch(query, handler)


def test_unsupported_era5_dates_are_rejected_before_http(
    query: WeatherHistoryQuery,
) -> None:
    query = replace(query, start_date=date(1939, 12, 31))

    def handler(_: httpx.Request) -> httpx.Response:
        pytest.fail("Unsupported dates must be rejected before HTTP.")

    with pytest.raises(ValueError, match="on or after 1940-01-01"):
        fetch(query, handler)


def test_records_version_from_selected_system_timezone_database(
    query: WeatherHistoryQuery, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    timezone = zoneinfo.ZoneInfo(query.location.timezone)
    zone_file = tmp_path / query.location.timezone
    zone_file.parent.mkdir()
    zone_file.touch()
    version_file = tmp_path / "tzdata.zi"
    version_file.write_text("# version 2025b\n", encoding="utf-8")
    monkeypatch.setattr(zoneinfo, "TZPATH", (str(tmp_path),))

    assert open_meteo._timezone_database_version(timezone) == "2025b"
    version_file.unlink()
    assert open_meteo._timezone_database_version(timezone) is None


def test_records_iana_version_from_bundled_timezone_database(
    query: WeatherHistoryQuery, monkeypatch: pytest.MonkeyPatch
) -> None:
    timezone = zoneinfo.ZoneInfo(query.location.timezone)
    synthetic_tzdata = ModuleType("tzdata")
    synthetic_tzdata.IANA_VERSION = "2025b"
    monkeypatch.setitem(sys.modules, "tzdata", synthetic_tzdata)
    monkeypatch.setattr(zoneinfo, "TZPATH", ())

    assert open_meteo._timezone_database_version(timezone) == "2025b"
