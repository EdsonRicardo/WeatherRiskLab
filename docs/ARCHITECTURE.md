# Architecture

Weather Risk Lab uses a Python modular monolith with hexagonal boundaries and a React client. The root `pyproject.toml` discovers packages under `backend/src` and tests under `backend/tests`.

| Layer | Responsibility |
| --- | --- |
| Domain | Insurance policies, weather observations, payout rules, and deterministic calculations. |
| Application | Use cases and the interfaces they need for external capabilities. |
| Infrastructure | Adapters for external weather data and, when introduced, persistence. |
| API | HTTP routes, transport schemas, and application wiring. |

The API calls application use cases. The application invokes the domain and owns interfaces for external dependencies as those needs arise. Infrastructure implements those interfaces. The domain depends only on Python's standard library and domain code. The React dashboard communicates with the backend through the HTTP contract. React hooks own policy draft, search, and backtest state. Material UI renders controls and results, and the chart components adapt API results to ECharts. See [ADR 0005](adr/0005-dashboard-weather-projection.md).

The API provides process health, location search, weather history, and backtesting under `/api/v1`. Pydantic schemas and routers own the HTTP contract. The application lifespan owns the shared outbound HTTP client and operation admission limits. See the [REST API guide](REST_API.md) and [ADR 0004](adr/0004-rest-api-contract.md). The domain exposes the single-observation `calculate_payout(policy, observation, coverage)` function from `weather_risk_lab.domain.payout`. The `weather` module owns observations and triggers, `policy` owns money and coverage configuration, and `payout` owns the annual state and the daily calculation. The domain uses only the Python standard library.

The caller owns accumulation of paid amounts and supplies the annual state for the correct policy. The application exposes the asynchronous `WeatherDataProvider.fetch_history(query)` port with a validated local date range and an immutable result. The infrastructure adapter uses a caller-managed HTTPX client to retrieve sequential ERA5 chunks. A pure `zoneinfo` planner maps dense UTC hours to consecutive local day offsets. For REST operations the API attaches one immutable plan to the internal weather query after admission. Planning runs in a worker under the existing semaphore and operation deadline. The adapter reuses the plan to request and aggregate hours. Direct calls to the adapter prepare their own plan when needed. The provider protocol and public DTOs retain their existing shape. Observations preserve the requested location. The weather history records grid coordinates and other provider metadata for each chunk. The application owns a separate geocoding port for location search, implemented by an Open-Meteo adapter. See [ADR 0002](adr/0002-local-civil-day-weather-history.md) and its [temporal revision in ADR 0006](adr/0006-historical-civil-day-transitions.md). The pure `domain.backtest.backtest` engine consumes ordered daily observations once and owns annual coverage state, annual results, and historical metrics. `application.backtesting.run_backtest` obtains history through the application port. `run_backtest_with_history` returns the effective policy, domain result, and exact weather history used. `backtest_weather_history` checks a preloaded history against the policy and calls the domain engine. See [ADR 0003](adr/0003-complete-year-backtesting.md).

See [ADR 0001](adr/0001-modular-monolith.md).
