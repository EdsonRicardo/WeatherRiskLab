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

The caller owns accumulation of paid amounts and supplies the annual state for the correct policy. Weather ingestion will validate IANA timezones and normalize timestamps into local dates. It will preserve the requested policy location on the domain observation and keep grid coordinates returned by the provider as separate provider metadata. Backtesting will coordinate date uniqueness, data completeness, and the annual state across observations.

See [ADR 0001](adr/0001-modular-monolith.md).
