# Roadmap

| Sprint | Scope |
| --- | --- |
| 0 | Bootstrap the repository, documentation, FastAPI health endpoint, React shell, and local tooling. |
| 1 | Domain model and deterministic daily payout calculation with explicit calendar-year coverage state. |
| 2 | Open-Meteo ERA5 integration, UTC hourly precipitation validation, and local civil-day aggregation. |
| 3 | Backtesting Engine. |
| 4 | [REST API](REST_API.md) for health, location search, weather history, and backtesting. |
| 5 | Risk Analytics Dashboard with policy configuration, annual results, weather charts, and provenance. |
| 6 | End-to-end integration. |
| 7 | Persistence and caching. |

Start each sprint after the project owner approves it. Introduce Pandas, NumPy, ECharts, SQLite, SQLAlchemy, Alembic, and MapLibre GL JS when their corresponding features need them.

Potential future work includes additional weather variables, linear and tiered payouts, geospatial analysis, insurance pricing, machine learning, and AI agents.
