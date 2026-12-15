# Architecture

Weather Risk Lab uses a Python modular monolith with hexagonal boundaries and a React client. The root `pyproject.toml` discovers packages under `backend/src` and tests under `backend/tests`.

| Layer | Responsibility |
| --- | --- |
| Domain | Insurance policies, weather observations, payout rules, and deterministic calculations. |
| Application | Use cases and the interfaces they need for external capabilities. |
| Infrastructure | Adapters for external weather data and, when introduced, persistence. |
| API | HTTP routes, transport schemas, and application wiring. |

The API calls application use cases. The application invokes the domain and owns interfaces for external dependencies as those needs arise. Infrastructure implements those interfaces. The domain depends only on Python's standard library and domain code. The React client communicates with the backend through the HTTP contract.

Sprint 0 establishes the package boundaries and provides a process-level health endpoint at `GET /api/v1/health`. Weather ingestion and domain calculations enter through their dedicated sprints.

See [ADR 0001](adr/0001-modular-monolith.md).
