import asyncio

import httpx
import pytest

from weather_risk_lab.application.geocoding import GeocodingQuery
from weather_risk_lab.application.provider_errors import ProviderFailure
from weather_risk_lab.infrastructure.open_meteo_geocoding import (
    GeocodingProviderError,
    OpenMeteoGeocodingProvider,
)


def search(handler, delays: list[float] | None = None):
    async def record_delay(delay: float) -> None:
        assert delays is not None, "Unexpected retry"
        delays.append(delay)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenMeteoGeocodingProvider(client, sleep=record_delay)
            return await provider.search(GeocodingQuery("London", 2, "GB"))

    return asyncio.run(scenario())


def synthetic_match(**updates) -> dict:
    return {
        "name": "London",
        "id": 1,
        "latitude": 51.5074,
        "longitude": -0.1278,
        "timezone": "Europe/London",
        **updates,
    }


def test_geocoding_sends_exact_parameters_and_preserves_result_order() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert (
            str(request.url.copy_with(query=None))
            == "https://geocoding-api.open-meteo.com/v1/search"
        )
        assert dict(request.url.params) == {
            "name": "London",
            "count": "2",
            "language": "en",
            "format": "json",
            "countryCode": "GB",
        }
        assert request.extensions["timeout"] == {
            "connect": 2,
            "read": 4,
            "write": 2,
            "pool": 2,
        }
        return httpx.Response(
            200,
            json={
                "results": [
                    synthetic_match(id=5, country="United Kingdom"),
                    synthetic_match(id=1, admin2=" "),
                ],
            },
        )

    results = search(handler)
    assert [match.provider_location_id for match in results] == [5, 1]
    assert results[0].country == "United Kingdom"
    assert results[1].admin2 is None


@pytest.mark.parametrize("payload", [{"results": []}, {"generationtime_ms": 0.3}])
def test_only_recognized_no_match_payloads_return_empty(payload: dict) -> None:
    assert search(lambda _: httpx.Response(200, json=payload)) == ()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        [],
        {"generationtime_ms": True},
        {"generationtime_ms": 0.3, "unknown": 1},
        {"error": True, "reason": "bad lookup"},
        {"results": "unexpected"},
        {"results": [None]},
        {"results": [synthetic_match(latitude=True)]},
        {"results": [synthetic_match(longitude=181)]},
        {"results": [synthetic_match(id=True)]},
        {"results": [synthetic_match(timezone=None)]},
        {"results": [synthetic_match(timezone="Invalid/Zone")]},
        {"results": [synthetic_match(admin1=123)]},
        {"results": [synthetic_match()] * 3},
    ],
)
def test_malformed_geocoding_responses_are_not_successes(payload) -> None:
    with pytest.raises(GeocodingProviderError) as error:
        search(lambda _: httpx.Response(200, json=payload))
    assert error.value.failure is ProviderFailure.INVALID_DATA


def test_invalid_geocoding_json_is_not_retried() -> None:
    with pytest.raises(GeocodingProviderError, match="invalid JSON"):
        search(lambda _: httpx.Response(200, content="["))


@pytest.mark.parametrize(
    ("status", "header", "delay"), [(500, None, 1), (503, "2", 2), (503, "bad", 1)]
)
def test_geocoding_retries_eligible_http_errors_once(status, header, delay) -> None:
    delays = []
    headers = {"Retry-After": header} if header else {}

    def handler(_):
        if not delays:
            return httpx.Response(status, headers=headers)
        return httpx.Response(200, json={"results": []})

    assert search(handler, delays) == ()
    assert delays == [delay]


def test_geocoding_never_retries_rate_limit_or_long_retry_after() -> None:
    for status, failure in [
        (429, ProviderFailure.RATE_LIMIT),
        (503, ProviderFailure.UNAVAILABLE),
    ]:
        with pytest.raises(GeocodingProviderError) as error:
            search(lambda _: httpx.Response(status, headers={"Retry-After": "30"}))
        assert error.value.failure is failure
        assert error.value.retry_after == "30"


@pytest.mark.parametrize(
    ("problem", "failure"),
    [
        (httpx.ReadTimeout, ProviderFailure.TIMEOUT),
        (httpx.ConnectError, ProviderFailure.CONNECTION),
    ],
)
def test_geocoding_retries_transport_failures_only_once(problem, failure) -> None:
    delays = []
    calls = []

    def handler(request):
        calls.append(request)
        raise problem("synthetic transport failure", request=request)

    with pytest.raises(GeocodingProviderError) as error:
        search(handler, delays)
    assert delays == [1]
    assert len(calls) == 2
    assert error.value.failure is failure
