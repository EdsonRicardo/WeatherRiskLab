import asyncio
from threading import Event

import httpx
import pytest

from weather_risk_lab.api.dependencies import (
    OperationLimits,
    get_geocoding_provider,
    get_weather_provider,
)
from weather_risk_lab.api.main import create_app
from weather_risk_lab.api.schemas.backtests import LONDON_REQUEST
from weather_risk_lab.application import _worker, backtesting
from weather_risk_lab.application.weather_history import WeatherProviderError
from weather_risk_lab.infrastructure import local_precipitation

WEATHER = "/api/v1/weather/history"
BACKTESTS = "/api/v1/backtests"
HEALTH = "/api/v1/health"
LOCATION_SEARCH = "/api/v1/locations/search"
PARAMS = {
    "name": "London",
    "latitude": 51.5,
    "longitude": -0.12,
    "timezone": "Europe/London",
    "start_date": "2024-02-28",
    "end_date": "2024-02-29",
}
ONE_YEAR = {**LONDON_REQUEST, "coverage_start": "2024-01-01"}


def client_for(app) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    )


def test_capacity_rejects_fifth_concurrent_request_and_recovers_after_cancellation(
    weather_provider,
) -> None:
    async def scenario() -> None:
        admitted = asyncio.Event()
        resume = asyncio.Event()
        calls = 0

        class BlockingWeather:
            async def fetch_history(self, query):
                nonlocal calls
                calls += 1
                if calls == 4:
                    admitted.set()
                await resume.wait()
                return await weather_provider.fetch_history(query)

        app = create_app(limits=OperationLimits(capacity_timeout=0))
        app.dependency_overrides[get_weather_provider] = BlockingWeather
        async with app.router.lifespan_context(app), client_for(app) as client:
            tasks = [
                asyncio.create_task(client.get(WEATHER, params=PARAMS))
                for _ in range(4)
            ]
            try:
                await asyncio.wait_for(admitted.wait(), 5)
                assert (await client.get(HEALTH)).json() == {"status": "ok"}
                response = await client.get(WEATHER, params=PARAMS)
                assert response.status_code == 503
                assert response.json()["error"]["code"] == "service_busy"
                assert calls == 4
                tasks[0].cancel()
                with pytest.raises(asyncio.CancelledError):
                    await tasks[0]
            finally:
                resume.set()
                await asyncio.gather(*tasks, return_exceptions=True)

            assert (await client.get(WEATHER, params=PARAMS)).status_code == 200

    asyncio.run(scenario())


def test_provider_failure_releases_permit(weather_provider) -> None:
    async def scenario() -> None:
        attempts = 0

        class FailsOnce:
            async def fetch_history(self, query):
                nonlocal attempts
                attempts += 1
                if attempts == 1:
                    raise WeatherProviderError("synthetic failure")
                return await weather_provider.fetch_history(query)

        app = create_app(limits=OperationLimits(weather_capacity=1, capacity_timeout=0))
        app.dependency_overrides[get_weather_provider] = FailsOnce
        async with app.router.lifespan_context(app), client_for(app) as client:
            assert (await client.get(WEATHER, params=PARAMS)).status_code == 502
            assert (await client.get(WEATHER, params=PARAMS)).status_code == 200

    asyncio.run(scenario())


def test_cancelled_backtest_holds_permit_until_cpu_worker_finishes(
    weather_provider, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario() -> None:
        original = backtesting.backtest_weather_history
        worker_started = asyncio.Event()
        worker_can_finish = Event()
        worker_finished = Event()
        loop = asyncio.get_running_loop()

        def blocking_backtest(policy, history):
            loop.call_soon_threadsafe(worker_started.set)
            try:
                assert worker_can_finish.wait(5)
                return original(policy, history)
            finally:
                worker_finished.set()

        monkeypatch.setattr(backtesting, "backtest_weather_history", blocking_backtest)
        app = create_app(limits=OperationLimits(weather_capacity=1, capacity_timeout=0))
        app.dependency_overrides[get_weather_provider] = lambda: weather_provider
        async with app.router.lifespan_context(app), client_for(app) as client:
            task = asyncio.create_task(client.post(BACKTESTS, json=ONE_YEAR))
            try:
                await asyncio.wait_for(worker_started.wait(), 5)
                task.cancel()
                await asyncio.sleep(0)
                task.cancel()
                health = await client.get(HEALTH)
                assert health.json() == {"status": "ok"}
                assert not task.done()
                assert not worker_finished.is_set()
                assert (await client.get(WEATHER, params=PARAMS)).status_code == 503
            finally:
                worker_can_finish.set()
                with pytest.raises(asyncio.CancelledError):
                    await task
            assert worker_finished.is_set()
            assert (await client.get(WEATHER, params=PARAMS)).status_code == 200

    asyncio.run(scenario())


def test_weather_deadline_cancels_upstream_and_releases_capacity(
    weather_provider, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario() -> None:
        started = asyncio.Event()
        cancelled = asyncio.Event()
        original_timeout = asyncio.timeout_at
        scope = None

        def record_deadline(deadline):
            nonlocal scope
            scope = original_timeout(deadline)
            return scope

        class StalledProvider:
            async def fetch_history(self, query):
                started.set()
                try:
                    await asyncio.Future()
                finally:
                    cancelled.set()

        monkeypatch.setattr(asyncio, "timeout_at", record_deadline)
        app = create_app(limits=OperationLimits(weather_capacity=1, capacity_timeout=0))
        app.dependency_overrides[get_weather_provider] = StalledProvider
        async with app.router.lifespan_context(app), client_for(app) as client:
            task = asyncio.create_task(client.get(WEATHER, params=PARAMS))
            try:
                await asyncio.wait_for(started.wait(), 5)
                assert scope is not None
                scope.reschedule(asyncio.get_running_loop().time())
                result = await task
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
            assert result.status_code == 504
            assert result.json()["error"]["code"] == "operation_timeout"
            assert cancelled.is_set()
            app.dependency_overrides[get_weather_provider] = lambda: weather_provider
            assert (await client.get(WEATHER, params=PARAMS)).status_code == 200

    asyncio.run(scenario())


def test_timed_out_backtest_retains_permit_during_worker_cleanup(
    weather_provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        from weather_risk_lab.api import dependencies

        worker_started = asyncio.Event()
        worker_can_finish = Event()
        worker_finished = Event()
        deadline_entered = asyncio.Event()
        operation_cancelled = asyncio.Event()
        original_timeout = asyncio.timeout_at
        original_shield = asyncio.shield
        scope = None
        loop = asyncio.get_running_loop()
        original_backtest = backtesting.backtest_weather_history

        def instrumented_timeout(deadline):
            nonlocal scope
            scope = original_timeout(deadline)
            deadline_entered.set()
            return scope

        async def instrumented_shield(future):
            try:
                return await original_shield(future)
            except asyncio.CancelledError:
                operation_cancelled.set()
                raise

        def blocking_backtest(policy, history):
            loop.call_soon_threadsafe(worker_started.set)
            try:
                assert worker_can_finish.wait(5)
                return original_backtest(policy, history)
            finally:
                worker_finished.set()

        monkeypatch.setattr(dependencies.asyncio, "timeout_at", instrumented_timeout)
        monkeypatch.setattr(_worker.asyncio, "shield", instrumented_shield)
        monkeypatch.setattr(backtesting, "backtest_weather_history", blocking_backtest)
        app = create_app(limits=OperationLimits(weather_capacity=1, capacity_timeout=0))
        app.dependency_overrides[get_weather_provider] = lambda: weather_provider
        async with app.router.lifespan_context(app), client_for(app) as client:
            task = asyncio.create_task(client.post(BACKTESTS, json=ONE_YEAR))
            try:
                await asyncio.wait_for(deadline_entered.wait(), 5)
                await asyncio.wait_for(worker_started.wait(), 5)
                scope.reschedule(loop.time())
                await asyncio.wait_for(operation_cancelled.wait(), 5)
                assert not task.done()
                assert (await client.get(WEATHER, params=PARAMS)).status_code == 503
            finally:
                worker_can_finish.set()
                response = await task

            assert worker_finished.is_set()
            assert response.status_code == 504
            assert response.json()["error"]["code"] == "operation_timeout"
            assert (await client.get(WEATHER, params=PARAMS)).status_code == 200

    asyncio.run(scenario())


def test_geocoding_deadline_cancels_lookup() -> None:
    async def scenario() -> None:
        cancelled = asyncio.Event()

        class StalledGeocoding:
            async def search(self, query):
                try:
                    await asyncio.Future()
                finally:
                    cancelled.set()

        app = create_app(limits=OperationLimits(geocoding_deadline=0))
        app.dependency_overrides[get_geocoding_provider] = StalledGeocoding
        async with app.router.lifespan_context(app), client_for(app) as client:
            response = await client.get(LOCATION_SEARCH, params={"q": "London"})
            assert response.status_code == 504
            assert response.json()["error"]["code"] == "operation_timeout"
            assert cancelled.is_set()

    asyncio.run(scenario())


def test_lifespan_owns_client_and_wires_geocoding() -> None:
    async def scenario() -> None:
        requests = []
        upstream = httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: (
                    requests.append(request)
                    or httpx.Response(200, json={"generationtime_ms": 0.1})
                )
            )
        )
        app = create_app(client_factory=lambda: upstream)
        async with app.router.lifespan_context(app), client_for(app) as client:
            assert not upstream.is_closed
            assert (await client.get(HEALTH)).status_code == 200
            assert requests == []
            response = await client.get(LOCATION_SEARCH, params={"q": "London"})
            assert response.status_code == 200
            assert response.json()["results"] == []
            assert len(requests) == 1
            assert requests[0].url.host == "geocoding-api.open-meteo.com"
        assert upstream.is_closed

    asyncio.run(scenario())


def test_cors_and_openapi_contracts() -> None:
    async def scenario() -> None:
        app = create_app()
        async with client_for(app) as client:
            preflight = await client.options(
                BACKTESTS,
                headers={
                    "Origin": "http://localhost:5173",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Content-Type",
                },
            )
            assert preflight.status_code == 200
            assert (
                preflight.headers["Access-Control-Allow-Origin"]
                == "http://localhost:5173"
            )
            disallowed = await client.get(
                HEALTH, headers={"Origin": "https://other.example"}
            )
            assert "Access-Control-Allow-Origin" not in disallowed.headers
            allowed = await client.get(
                HEALTH, headers={"Origin": "http://127.0.0.1:5173"}
            )
            assert allowed.headers["Access-Control-Expose-Headers"] == "Retry-After"
            assert "Access-Control-Allow-Credentials" not in allowed.headers

            schema = (await client.get("/openapi.json")).json()
            assert set(schema["paths"]) == {HEALTH, WEATHER, BACKTESTS, LOCATION_SEARCH}
            components = schema["components"]["schemas"]
            post = schema["paths"][BACKTESTS]["post"]
            assert post["responses"]["422"]["content"]["application/json"]["schema"][
                "$ref"
            ].endswith("/ErrorResponse")
            assert components["BacktestRequest"]["additionalProperties"] is False
            assert (
                components["MoneyRequest"]["properties"]["amount"]["type"] == "string"
            )
            assert components["ExactMoneyResponse"]["properties"]["amount"][
                "pattern"
            ].endswith("{2}$")
            estimate = components["EstimatedMoneyResponse"]["properties"]
            assert estimate["amount"]["type"] == "string"
            assert estimate["currency"]["const"] == "GBP"
            metrics = components["HistoricalRiskMetricsResponse"]["properties"]
            assert metrics["historical_burn_rate"]["type"] == "string"
            assert {
                option["type"] for option in metrics["empirical_return_period"]["anyOf"]
            } == {"string", "null"}

    asyncio.run(scenario())


@pytest.mark.parametrize("cancel_by_deadline", [False, True])
def test_planning_runs_off_loop_and_holds_capacity_until_worker_exits(
    weather_provider, monkeypatch: pytest.MonkeyPatch, cancel_by_deadline: bool
) -> None:
    async def scenario() -> None:
        started = asyncio.Event()
        cancellation_seen = asyncio.Event()
        release = Event()
        loop = asyncio.get_running_loop()
        original_plan = local_precipitation.plan_civil_days
        original_timeout = asyncio.timeout_at
        original_shield = asyncio.shield
        scope = None

        def delayed_plan(query, timezone):
            loop.call_soon_threadsafe(started.set)
            assert release.wait(5)
            return original_plan(query, timezone)

        def record_deadline(deadline):
            nonlocal scope
            scope = original_timeout(deadline)
            return scope

        async def record_cancellation(worker):
            try:
                return await original_shield(worker)
            except asyncio.CancelledError:
                cancellation_seen.set()
                raise

        monkeypatch.setattr(local_precipitation, "plan_civil_days", delayed_plan)
        monkeypatch.setattr(asyncio, "timeout_at", record_deadline)
        monkeypatch.setattr(asyncio, "shield", record_cancellation)
        app = create_app(limits=OperationLimits(weather_capacity=1, capacity_timeout=0))
        app.dependency_overrides[get_weather_provider] = lambda: weather_provider
        async with app.router.lifespan_context(app), client_for(app) as client:
            task = asyncio.create_task(client.get(WEATHER, params=PARAMS))
            try:
                await asyncio.wait_for(started.wait(), 5)
                assert (await client.get(HEALTH)).json() == {"status": "ok"}
                if cancel_by_deadline:
                    assert scope is not None
                    scope.reschedule(loop.time())
                else:
                    task.cancel()
                await asyncio.wait_for(cancellation_seen.wait(), 5)
                assert not task.done()
                assert (await client.get(WEATHER, params=PARAMS)).status_code == 503
                assert weather_provider.queries == []
            finally:
                release.set()
                (outcome,) = await asyncio.gather(task, return_exceptions=True)
            if cancel_by_deadline:
                assert outcome.status_code == 504
                assert outcome.json()["error"]["code"] == "operation_timeout"
            else:
                assert isinstance(outcome, asyncio.CancelledError)
            assert weather_provider.queries == []
            assert (await client.get(WEATHER, params=PARAMS)).status_code == 200

    asyncio.run(scenario())
