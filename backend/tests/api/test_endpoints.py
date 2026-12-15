import asyncio
import copy
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, timedelta
from decimal import ROUND_UP, Inexact, Rounded, localcontext

import httpx
import pytest

from weather_risk_lab.api.dependencies import (
    get_geocoding_provider,
    get_weather_provider,
)
from weather_risk_lab.api.main import create_app
from weather_risk_lab.api.schemas.backtests import LONDON_REQUEST, BacktestResponse
from weather_risk_lab.application.geocoding import GeocodingMatch, GeocodingQuery
from weather_risk_lab.application.provider_errors import ProviderFailure
from weather_risk_lab.application.weather_history import WeatherProviderError
from weather_risk_lab.domain.weather import Location

BACKTESTS = "/api/v1/backtests"
WEATHER = "/api/v1/weather/history"
LOCATIONS = "/api/v1/locations/search"
WEATHER_PARAMS = {
    "name": "London",
    "latitude": 51.5074,
    "longitude": -0.1278,
    "timezone": "Europe/London",
    "start_date": "2024-02-28",
    "end_date": "2024-03-01",
}
FIVE_YEAR_POLICY = {**LONDON_REQUEST, "coverage_start": "2020-01-01"}


@asynccontextmanager
async def api_client(
    weather_provider=None, geocoding_provider=None
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()
    if weather_provider is not None:
        app.dependency_overrides[get_weather_provider] = lambda: weather_provider
    if geocoding_provider is not None:
        app.dependency_overrides[get_geocoding_provider] = lambda: geocoding_provider
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            yield client


def call(
    method: str, path: str, *, weather_provider=None, geocoding_provider=None, **kwargs
):
    async def run():
        async with api_client(weather_provider, geocoding_provider) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(run())


def assert_error(response: httpx.Response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    payload = response.json()
    assert set(payload) == {"error"}
    error = payload["error"]
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == code
    assert error["message"]
    assert isinstance(error["details"], list)
    return error


def test_location_search_preserves_order_and_reports_optional_metadata() -> None:
    class FakeGeocoding:
        async def search(self, query: GeocodingQuery) -> tuple[GeocodingMatch, ...]:
            assert query == GeocodingQuery("London", 2, "GB")
            return (
                GeocodingMatch(
                    Location("London", 51.5, -0.12, "Europe/London"), 2, "UK", "GB"
                ),
                GeocodingMatch(
                    Location("London", 52, -0.1, "Europe/London"), 1, admin1="England"
                ),
            )

    response = call(
        "GET",
        LOCATIONS,
        params={"q": " London ", "limit": 2, "country_code": "GB"},
        geocoding_provider=FakeGeocoding(),
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["provider"] == "open-meteo"
    assert [item["provider_location_id"] for item in payload["results"]] == [2, 1]
    assert payload["results"][0]["location"]["timezone"] == "Europe/London"
    assert payload["results"][0]["admin1"] is None


def test_successful_empty_location_search() -> None:
    class EmptyGeocoding:
        async def search(self, query) -> tuple:
            return ()

    response = call(
        "GET", LOCATIONS, geocoding_provider=EmptyGeocoding(), params={"q": "No match"}
    )

    assert response.status_code == 200
    assert response.json() == {"provider": "open-meteo", "results": []}


@pytest.mark.parametrize(
    "params",
    [{"q": "x"}, {"q": "London", "limit": 21}, {"q": "London", "language": "pt"}],
)
def test_location_validation_does_not_call_provider(params: dict) -> None:
    class NoCalls:
        async def search(self, query):
            pytest.fail("Invalid search reached the provider.")

    assert_error(
        call("GET", LOCATIONS, geocoding_provider=NoCalls(), params=params),
        422,
        "validation_error",
    )


def test_weather_history_accepts_partial_year_and_preserves_provenance(
    weather_provider,
) -> None:
    response = call(
        "GET", WEATHER, weather_provider=weather_provider, params=WEATHER_PARAMS
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["query"]["location"]["latitude"] == 51.5074
    assert result["query"]["variable"] == "daily_precipitation"
    assert result["unit"] == "mm"
    assert [item["date"] for item in result["observations"]] == [
        "2024-02-28",
        "2024-02-29",
        "2024-03-01",
    ]
    source = result["provenance"]["sources"][0]
    assert source["grid_latitude"] == 51.5
    assert source["requested_model"] == "era5"
    assert source["confirmed_model"] is None
    assert source["retrieved_at"] == "2025-01-15T12:00:00Z"


def test_five_year_backtest_returns_complete_synthetic_results_and_fetches_once(
    weather_provider,
) -> None:
    response = call(
        "POST", BACKTESTS, weather_provider=weather_provider, json=FIVE_YEAR_POLICY
    )

    assert response.status_code == 200, response.text
    contract = BacktestResponse.model_validate_json(response.content)
    result = response.json()
    assert contract.policy.payout.amount == "10000.00"
    assert len(weather_provider.queries) == 1
    assert [row["gross_payout"]["amount"] for row in result["annual_results"]] == [
        "30000.00",
        "0.00",
        "120000.00",
        "50000.00",
        "20000.00",
    ]
    assert [row["actual_payout"]["amount"] for row in result["annual_results"]] == [
        "30000.00",
        "0.00",
        "100000.00",
        "50000.00",
        "20000.00",
    ]
    assert [row["coverage_exhausted"] for row in result["annual_results"]] == [
        False,
        False,
        True,
        False,
        False,
    ]
    assert result["metrics"] == {
        "years_analyzed": 5,
        "total_observations": 1827,
        "total_triggered_days": 22,
        "total_positive_payable_days": 20,
        "total_gross_payout": {"amount": "220000.00", "currency": "GBP"},
        "total_actual_payout": {"amount": "200000.00", "currency": "GBP"},
        "expected_annual_loss": {"amount": "40000", "currency": "GBP"},
        "historical_burn_rate": "0.4",
        "annual_trigger_probability": "0.8",
        "maximum_annual_payout": {"amount": "100000.00", "currency": "GBP"},
        "years_with_exhausted_coverage": 1,
        "annual_coverage_exhaustion_frequency": "0.2",
        "empirical_return_period": "1.25",
    }
    assert result["provenance"]["hourly_observation_count"] == 1827 * 24
    assert result["provenance"]["sources"][0]["confirmed_model"] is None
    assert "observations" not in result


def test_statistics_preserve_fractional_pennies_and_decimal_context(
    weather_provider,
) -> None:
    payload = copy.deepcopy(FIVE_YEAR_POLICY)
    payload["coverage_start"] = "2020-01-01"
    payload["coverage_end"] = "2022-12-31"
    payload["payout"]["amount"] = "0.01"
    payload["annual_coverage_limit"]["amount"] = "0.01"
    with localcontext() as context:
        context.prec = 2
        context.rounding = ROUND_UP
        context.Emax = 1
        context.Emin = -1
        context.traps[Inexact] = True
        context.traps[Rounded] = True
        response = call(
            "POST", BACKTESTS, weather_provider=weather_provider, json=payload
        )

    assert response.status_code == 200, response.text
    metrics = response.json()["metrics"]
    assert metrics["expected_annual_loss"] == {
        "amount": "0.006666666666666666666666666666666667",
        "currency": "GBP",
    }
    assert metrics["historical_burn_rate"] == "0.6666666666666666666666666666666667"
    assert metrics["empirical_return_period"] == "1.5"
    assert metrics["total_gross_payout"]["amount"] == "0.15"


def test_aggregate_response_can_exceed_monetary_input_limit(weather_provider) -> None:
    payload = copy.deepcopy(FIVE_YEAR_POLICY)
    payload["payout"]["amount"] = "1000000000.00"
    payload["annual_coverage_limit"]["amount"] = "500000000.00"

    response = call("POST", BACKTESTS, weather_provider=weather_provider, json=payload)

    assert response.status_code == 200, response.text
    metrics = response.json()["metrics"]
    assert metrics["total_gross_payout"]["amount"] == "22000000000.00"
    assert metrics["total_actual_payout"]["amount"] == "2000000000.00"


def test_zero_trigger_result_serializes_a_null_return_period(weather_provider) -> None:
    payload = {
        **FIVE_YEAR_POLICY,
        "coverage_start": "2021-01-01",
        "coverage_end": "2021-12-31",
    }
    response = call("POST", BACKTESTS, weather_provider=weather_provider, json=payload)

    assert response.status_code == 200, response.text
    assert response.json()["metrics"]["empirical_return_period"] is None
    assert response.json()["metrics"]["annual_trigger_probability"] == "0"


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("location.latitude", True, "validation_error"),
        ("location.longitude", 181, "validation_error"),
        ("location.timezone", "Mars/Olympus", "invalid_timezone"),
        ("location.timezone", "Asia/Kolkata", "invalid_weather_period"),
        ("trigger.threshold", True, "validation_error"),
        ("trigger.threshold", "20", "validation_error"),
        ("trigger.threshold", -1, "validation_error"),
        ("trigger.threshold", "Infinity", "validation_error"),
        ("trigger.variable", "temperature", "unsupported_parameter"),
        ("trigger.operator", "equal", "unsupported_parameter"),
        ("payout.strategy", "linear", "unsupported_parameter"),
        ("payout.currency", "USD", "unsupported_parameter"),
        ("annual_coverage_limit.currency", "USD", "unsupported_parameter"),
        ("payout.amount", 10000, "validation_error"),
        ("payout.amount", True, "validation_error"),
        ("payout.amount", "1e4", "validation_error"),
        ("payout.amount", "0.001", "validation_error"),
        ("payout.amount", "1000000000.01", "validation_error"),
        ("payout.amount", "10000000000", "validation_error"),
        ("annual_coverage_limit.amount", "0.00", "validation_error"),
        ("payout.extra", 1, "validation_error"),
        ("unexpected", True, "validation_error"),
        ("coverage_start", "2020-01-02", "invalid_backtest_period"),
        ("coverage_end", "2024-12-30", "invalid_backtest_period"),
        ("coverage_end", "2019-12-31", "invalid_period"),
        ("coverage_end", "2099-01-01", "invalid_backtest_period"),
        ("coverage_end", 1735603200, "validation_error"),
    ],
)
def test_invalid_backtest_rejected_before_provider(
    weather_provider, field: str, value: object, code: str
) -> None:
    payload = copy.deepcopy(FIVE_YEAR_POLICY)
    parent, separator, name = field.partition(".")
    if separator:
        payload[parent][name] = value
    else:
        payload[parent] = value

    response = call("POST", BACKTESTS, weather_provider=weather_provider, json=payload)

    assert_error(response, 422, code)
    assert weather_provider.queries == []


@pytest.mark.parametrize(
    ("start", "allowed"), [("2000-01-01", True), ("1999-01-01", False)]
)
def test_backtest_calendar_year_limit(
    weather_provider, start: str, allowed: bool
) -> None:
    payload = {**LONDON_REQUEST, "coverage_start": start}
    response = call("POST", BACKTESTS, weather_provider=weather_provider, json=payload)
    if allowed:
        assert response.status_code == 200, response.text
        assert len(weather_provider.queries) == 1
        assert response.json()["metrics"]["years_analyzed"] == 25
    else:
        assert_error(response, 422, "period_too_long")
        assert not weather_provider.queries


@pytest.mark.parametrize("days", [9150, 9151])
def test_weather_inclusive_day_limit(weather_provider, days: int) -> None:
    end = date(2024, 12, 31)
    params = {
        **WEATHER_PARAMS,
        "start_date": (end - timedelta(days=days - 1)).isoformat(),
        "end_date": end.isoformat(),
    }
    response = call("GET", WEATHER, weather_provider=weather_provider, params=params)
    if days == 9150:
        assert response.status_code == 200, response.text
        assert len(response.json()["observations"]) == days
        assert len(weather_provider.queries) == 1
    else:
        assert_error(response, 422, "period_too_long")
        assert not weather_provider.queries


def test_weather_rejects_duplicates_and_extra_query_fields(weather_provider) -> None:
    extra_params = {**WEATHER_PARAMS, "model": "other"}
    repeated = [*WEATHER_PARAMS.items(), ("longitude", "-0.2")]
    assert_error(
        call("GET", WEATHER, weather_provider=weather_provider, params=extra_params),
        422,
        "validation_error",
    )
    assert_error(
        call("GET", WEATHER, weather_provider=weather_provider, params=repeated),
        400,
        "ambiguous_query",
    )
    assert not weather_provider.queries


def test_weather_end_date_uses_the_requested_location_current_date(
    weather_provider, monkeypatch
) -> None:
    from datetime import UTC, datetime

    from weather_risk_lab.api import validation

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2025, 1, 1, 1, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(validation, "datetime", FixedDatetime)
    params = {
        **WEATHER_PARAMS,
        "timezone": "America/Los_Angeles",
        "start_date": "2024-12-31",
        "end_date": "2024-12-31",
    }
    assert_error(
        call("GET", WEATHER, weather_provider=weather_provider, params=params),
        422,
        "invalid_period",
    )
    assert not weather_provider.queries


@pytest.mark.parametrize("content_length", [None, "100", "20000"])
def test_body_limit_checks_actual_stream_size(
    weather_provider, content_length: str | None
) -> None:
    async def stream():
        yield b" " * 8192
        yield b" " * 8192
        yield json.dumps(FIVE_YEAR_POLICY).encode()

    headers = {"Content-Type": "application/json"}
    if content_length is not None:
        headers["Content-Length"] = content_length
    result = call(
        "POST",
        BACKTESTS,
        weather_provider=weather_provider,
        content=stream(),
        headers=headers,
    )
    assert_error(result, 413, "body_too_large")
    assert not weather_provider.queries


@pytest.mark.parametrize("body", [b"{", b'{"location":"\xff"}'])
def test_malformed_json_uses_public_error_envelope(
    weather_provider, body: bytes
) -> None:
    response = call(
        "POST",
        BACKTESTS,
        weather_provider=weather_provider,
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert_error(response, 400, "malformed_json")
    assert not weather_provider.queries


@pytest.mark.parametrize(
    ("failure", "provider_status", "retry_after", "status", "code", "forwarded"),
    [
        (ProviderFailure.CONNECTION, None, None, 502, "upstream_connection", None),
        (ProviderFailure.TIMEOUT, None, None, 504, "upstream_timeout", None),
        (ProviderFailure.INVALID_DATA, None, None, 502, "upstream_invalid_data", None),
        (ProviderFailure.UNAVAILABLE, 500, None, 502, "upstream_unavailable", None),
        (
            ProviderFailure.UNAVAILABLE,
            503,
            "invalid",
            502,
            "upstream_unavailable",
            None,
        ),
        (ProviderFailure.RATE_LIMIT, 429, "10", 503, "upstream_rate_limited", "10"),
        (
            ProviderFailure.RATE_LIMIT,
            429,
            "9\r\nX-Injected: bad",
            503,
            "upstream_rate_limited",
            None,
        ),
    ],
)
def test_upstream_errors_are_classified_without_provider_details(
    failure, provider_status, retry_after, status, code, forwarded
) -> None:
    class BrokenProvider:
        async def fetch_history(self, query):
            raise WeatherProviderError(
                "Synthetic sensitive provider details",
                failure=failure,
                status_code=provider_status,
                retry_after=retry_after,
            )

    response = call(
        "GET", WEATHER, weather_provider=BrokenProvider(), params=WEATHER_PARAMS
    )
    assert_error(response, status, code)
    assert response.headers.get("Retry-After") == forwarded
    assert "sensitive" not in response.text


def test_unexpected_value_error_is_not_a_client_error() -> None:
    class BrokenProvider:
        async def fetch_history(self, query):
            raise ValueError("Unexpected implementation detail")

    response = call(
        "POST", BACKTESTS, weather_provider=BrokenProvider(), json=FIVE_YEAR_POLICY
    )
    assert_error(response, 500, "internal_error")
    assert "implementation detail" not in response.text


def test_body_at_exact_limit_is_accepted_despite_inaccurate_header(
    weather_provider,
) -> None:
    body = json.dumps(FIVE_YEAR_POLICY).encode()
    padded = body + b" " * (16 * 1024 - len(body))
    response = call(
        "POST",
        BACKTESTS,
        weather_provider=weather_provider,
        content=padded,
        headers={"Content-Type": "application/json", "Content-Length": "20000"},
    )
    assert response.status_code == 200, response.text
    assert len(weather_provider.queries) == 1


@pytest.mark.parametrize("threshold", [float("nan"), float("inf"), float("-inf")])
def test_rejects_nonfinite_json_thresholds(weather_provider, threshold: float) -> None:
    payload = copy.deepcopy(FIVE_YEAR_POLICY)
    payload["trigger"]["threshold"] = threshold
    response = call(
        "POST",
        BACKTESTS,
        weather_provider=weather_provider,
        content=json.dumps(payload),
        headers={"Content-Type": "application/json"},
    )
    assert_error(response, 422, "validation_error")
    assert not weather_provider.queries


def test_real_weather_adapter_maps_incomplete_upstream_to_502() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.host == "archive-api.open-meteo.com"
            return httpx.Response(
                200,
                json={
                    "latitude": 51.5,
                    "longitude": -0.25,
                    "timezone": "GMT",
                    "utc_offset_seconds": 0,
                    "hourly_units": {"time": "iso8601", "precipitation": "mm"},
                    "hourly": {"time": [], "precipitation": []},
                },
            )

        upstream = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        app = create_app(client_factory=lambda: upstream)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver"
            ) as client:
                response = await client.get(WEATHER, params=WEATHER_PARAMS)
        assert_error(response, 502, "upstream_invalid_data")

    asyncio.run(scenario())


def test_optional_daily_weather_projection_preserves_backtest_contract(
    weather_provider,
) -> None:
    policy = {
        **LONDON_REQUEST,
        "coverage_start": "2021-01-01",
        "coverage_end": "2021-12-31",
    }
    default = call("POST", BACKTESTS, weather_provider=weather_provider, json=policy)
    explicit_false = call(
        "POST",
        BACKTESTS,
        weather_provider=weather_provider,
        json=policy,
        params={"include_weather_history": "false"},
    )
    projected = call(
        "POST",
        BACKTESTS,
        weather_provider=weather_provider,
        json=policy,
        params={"include_weather_history": "true"},
    )

    assert (
        default.status_code
        == explicit_false.status_code
        == projected.status_code
        == 200
    )
    assert len(weather_provider.queries) == 3
    assert default.content == explicit_false.content
    assert "weather_history" not in default.json()
    payload = projected.json()
    history = payload.pop("weather_history")
    assert payload == default.json()
    assert payload["metrics"]["empirical_return_period"] is None
    assert payload["provenance"]["sources"][0]["confirmed_model"] is None
    assert payload["policy"]["trigger"]["unit"] == "mm"
    assert history == {
        "unit": "mm",
        "observations": [
            {
                "date": (date(2021, 1, 1) + timedelta(days=index)).isoformat(),
                "value": 20.0,
            }
            for index in range(365)
        ],
    }


def test_projected_london_period_uses_one_provider_call(weather_provider) -> None:
    projected = call(
        "POST",
        BACKTESTS,
        weather_provider=weather_provider,
        json=LONDON_REQUEST,
        params={"include_weather_history": "true"},
    )

    assert projected.status_code == 200
    assert len(weather_provider.queries) == 1
    history = projected.json()["weather_history"]
    assert history["unit"] == "mm"
    assert [point["date"] for point in history["observations"]] == [
        (date(2000, 1, 1) + timedelta(days=index)).isoformat() for index in range(9132)
    ]
    assert history["observations"][0]["value"] == 20.0
    assert history["observations"][-1]["value"] == 20.0
    assert len(projected.content) < 600_000


@pytest.mark.parametrize(
    "params",
    [
        {"unknown": "true"},
        {"include_weather_history": "invalid"},
        [("include_weather_history", "true"), ("include_weather_history", "false")],
    ],
)
def test_invalid_projection_parameter_stops_before_provider(
    weather_provider, params
) -> None:
    response = call(
        "POST",
        BACKTESTS,
        weather_provider=weather_provider,
        json=LONDON_REQUEST,
        params=params,
    )
    assert response.status_code in {400, 422}
    assert not weather_provider.queries


def test_openapi_documents_the_optional_weather_projection() -> None:
    schema = call("GET", "/openapi.json").json()
    operation = schema["paths"][BACKTESTS]["post"]
    (parameter,) = operation["parameters"]
    assert parameter["name"] == "include_weather_history"
    assert parameter["schema"]["default"] is False
    models = operation["responses"]["200"]["content"]["application/json"]["schema"][
        "anyOf"
    ]
    assert {model["$ref"].split("/")[-1] for model in models} == {
        "BacktestResponse",
        "BacktestWithWeatherHistoryResponse",
    }
