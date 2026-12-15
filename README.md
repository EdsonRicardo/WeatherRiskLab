# Weather Risk Lab

An independent educational project for weather risk analysis and parametric insurance backtesting. The application provides a React risk analytics dashboard backed by the FastAPI REST API. The Python domain also provides a deterministic daily payout calculation for Excess Rainfall Insurance. See the [business rules](docs/BUSINESS_RULES.md) for its contract.

## Local prerequisites

Use Windows PowerShell 5.1, Python 3.13.17, Node.js 24.20.0, npm 11.19.0, and Git. Run commands from the project root.

```powershell
& 'C:\Users\edson\AppData\Local\Programs\Python\Python313\python.exe' -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -e '.[dev]'
npm.cmd --prefix frontend install --include=dev
```

The Python dependency ranges are defined in `pyproject.toml`. Pass `--include=dev` to npm so development tooling is installed even when `NODE_ENV` is set to `production`. For a clean, reproducible frontend install from `frontend/package-lock.json`, run `npm.cmd --prefix frontend ci --include=dev`. Use `install --include=dev` when updating dependencies and their lockfile.

## Run locally

```powershell
.\scripts\start.ps1
```

Press Ctrl+C to stop the services. To run them separately, use `scripts/start-backend.ps1` and `scripts/start-frontend.ps1`, or start the existing backend and frontend run configurations in IntelliJ.

The dashboard's public API origin defaults to `http://127.0.0.1:8000`. To override it for a local frontend run, set `VITE_API_BASE_URL` in the PowerShell session before startup or in `frontend/.env.local`. Keep the URL free of credentials. The local frontend runs at `http://127.0.0.1:5173`.

Open the dashboard, select **Load London preset**, and then select **Run backtest** to retrieve the canonical 2000?2024 reference run. The preset sets the documented coordinates, timezone, threshold, payout, and limit locally. Loading it sends no geocoding or backtest request. For other locations, type a name and select a result. Historical metrics and charts appear once the API returns a complete result.

See [ADR 0005](docs/adr/0005-dashboard-weather-projection.md) for the dashboard architecture, precision, and cancellation behavior.

| Service | URL |
| --- | --- |
| Web application | http://127.0.0.1:5173 |
| Health endpoint | http://127.0.0.1:8000/api/v1/health |
| API documentation | http://127.0.0.1:8000/docs |

The v1 REST API exposes process health, location search, weather history, and backtesting. See the [REST API guide](docs/REST_API.md) for contracts, examples, and limits.

Run the optional API smoke test in a second PowerShell terminal while the backend is running. It submits the London reference backtest once.

```powershell
& .\.venv\Scripts\python.exe .\scripts\smoke_api.py
```

## Checks

```powershell
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -m pytest
& .\.venv\Scripts\python.exe -m ruff check .
& .\.venv\Scripts\python.exe -m ruff format --check .
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run format:check
npm.cmd --prefix frontend run test
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

If Windows denies access to the default Pytest temporary directory, run the suite with a dedicated temporary directory under the project root.

```powershell
& .\.venv\Scripts\python.exe -m pytest -W always -ra --basetemp=".pytest_tmp"
```

With both services running, verify the health response and the frontend HTTP status.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:5173).StatusCode
```

See the [architecture](docs/ARCHITECTURE.md), [requirements](docs/REQUIREMENTS.md), [business rules](docs/BUSINESS_RULES.md), [roadmap](docs/ROADMAP.md), and [glossary](docs/GLOSSARY.md).

## Historical weather data

The Python application can retrieve a complete daily precipitation series from the Open-Meteo Historical Weather API. The adapter uses ERA5 hourly precipitation in UTC and aggregates it into local civil days. Install the project dependencies to make the IANA timezone database available on Windows.

Run the optional London smoke test from the project root. It contacts Open-Meteo and prints the actual observation counts, total precipitation, and source metadata.

```powershell
& .\.venv\Scripts\python.exe .\scripts\smoke_open_meteo.py
```

The regular Pytest suite uses synthetic responses and makes no external requests. The smoke test requires network access to `archive-api.open-meteo.com`. See the [weather ingestion ADR](docs/adr/0002-local-civil-day-weather-history.md) for source attribution and integration details.

## Historical backtesting

The Python engine evaluates consecutive complete calendar years and produces annual payouts and empirical historical risk metrics. See the [backtesting ADR](docs/adr/0003-complete-year-backtesting.md).

Run the optional London backtest from the project root to fetch real ERA5 observations and print annual results, historical metrics, source metadata, and timings. This command accesses the Open-Meteo API.

```powershell
& .\.venv\Scripts\python.exe .\scripts\smoke_backtest.py
```

See the [Sprint 0 validation report](docs/SPRINT_0_VALIDATION.md) for manual and automated results and the sandbox restrictions encountered during bootstrap.
