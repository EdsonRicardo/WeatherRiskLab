# Architecture

Weather Risk Lab uses a Python modular monolith with hexagonal boundaries and a React client. The root `pyproject.toml` discovers packages under `backend/src` and tests under `backend/tests`.

| Layer | Responsibility |
| --- | --- |
| Domain | Insurance policies, weather observations, payout rules, and deterministic calculations. |
| Application | Use cases and the interfaces they need for external capabilities. |
| Infrastructure | Adapters for external weather data and, when introduced, persistence. |
| API | HTTP routes, transport schemas, and application wiring. |

The API calls application use cases. The application invokes the domain and owns interfaces for external dependencies as those needs arise. Infrastructure implements those interfaces. The domain depends only on Python's standard library and domain code. The React client communicates with the backend through the HTTP contract.

The API provides a process-level health endpoint at `GET /api/v1/health`. The domain exposes the single-observation `calculate_payout(policy, observation, coverage)` function from `weather_risk_lab.domain.payout`. The `weather` module owns observations and triggers, `policy` owns money and coverage configuration, and `payout` owns the annual state and the daily calculation. The domain uses only the Python standard library.

The caller owns accumulation of paid amounts and supplies the annual state for the correct policy. The application exposes the asynchronous `WeatherDataProvider.fetch_history(query)` port with a validated local date range and an immutable result. The infrastructure adapter uses a caller-managed HTTPX client to retrieve sequential ERA5 chunks. It resolves local civil-day boundaries with `zoneinfo` and delegates aggregation to a pure function. Observations preserve the requested location. The weather history records grid coordinates and other provider metadata for each chunk. See [ADR 0002](adr/0002-local-civil-day-weather-history.md). The pure `domain.backtest.backtest` engine consumes ordered daily observations once and owns annual coverage state, annual results, and historical metrics. `application.backtesting.run_backtest` obtains history through the application port. `backtest_weather_history` checks a preloaded history against the policy and calls the domain engine. See [ADR 0003](adr/0003-complete-year-backtesting.md).

See [ADR 0001](adr/0001-modular-monolith.md).
