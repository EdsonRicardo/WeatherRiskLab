# Weather Risk Lab

An independent educational project for weather risk analysis and parametric insurance backtesting. The application provides a FastAPI health endpoint and a React landing page. The Python domain also provides a deterministic daily payout calculation for Excess Rainfall Insurance. See the [business rules](docs/BUSINESS_RULES.md) for its contract.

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

Press Ctrl+C to stop the services. To run them separately, use `scripts/start-backend.ps1` and `scripts/start-frontend.ps1`.

| Service | URL |
| --- | --- |
| Web application | http://127.0.0.1:5173 |
| Health endpoint | http://127.0.0.1:8000/api/v1/health |
| API documentation | http://127.0.0.1:8000/docs |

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

With both services running, verify the health response and the frontend HTTP status.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:5173).StatusCode
```

See the [architecture](docs/ARCHITECTURE.md), [requirements](docs/REQUIREMENTS.md), [business rules](docs/BUSINESS_RULES.md), [roadmap](docs/ROADMAP.md), and [glossary](docs/GLOSSARY.md).

See the [Sprint 0 validation report](docs/SPRINT_0_VALIDATION.md) for manual and automated results and the sandbox restrictions encountered during bootstrap.
