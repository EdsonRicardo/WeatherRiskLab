# Sprint 0 validation

Sprint 0 contains a FastAPI health endpoint, a React and Material UI landing page, and PowerShell 5.1 scripts for local startup. The Python package uses a source layout and defines API, application, domain, and infrastructure boundaries. See the [architecture](ARCHITECTURE.md) and [local commands](../README.md).

## Manual validation in IntelliJ PowerShell

The project owner confirmed the Python 3.13.17 virtual environment and editable install with development dependencies. Pytest reported one passing test and one warning. Ruff lint and format checks passed.

The first npm install omitted development dependencies because `NODE_ENV` was set to `production`. Installing with `--include=dev` resolved the issue. Vitest reported one passing test, and ESLint, TypeScript, and the Vite production build passed. The manual build produced a 558.04 kB JavaScript bundle with a chunk-size warning. The project owner started both services with `scripts/start.ps1` and verified the frontend, the versioned health endpoint, and Swagger UI on the default ports.

## Codex validation after final corrections

| Check | Result |
| --- | --- |
| Backend dependency metadata | `pip check` passed in the project virtual environment. |
| Backend lint and formatting | Both Ruff checks passed in the project workspace. Seven files were already formatted. |
| Backend test | Pytest passed with warnings enabled in a temporary source copy using the project virtual environment. |
| Frontend lockfile | `npm ls --depth=0 --include=dev` and a dry-run install passed in the workspace. A clean `npm ci --offline --no-audit --include=dev` completed from the lockfile in the temporary copy. npm reported a deprecation notice for the locked ESLint 9 release. |
| Frontend checks | Prettier, ESLint, TypeScript, Vitest, and the Vite build passed in the temporary copy. Vitest reported one passing test. This run produced a 303.36 kB JavaScript bundle without a chunk-size warning. |
| Runtime smoke test | Uvicorn and Vite ran from the temporary copy on ports 18000 and 15173. The frontend, `/api/v1/health`, and `/docs` returned HTTP 200. |

The Pytest warning was reproduced before the correction. Starlette's `TestClient` emitted a `StarletteDeprecationWarning` for its integration with HTTPX. The test now sends the request through HTTPX's `ASGITransport`, exercising the real FastAPI route. The corrected run reported one passing test with no warnings.

## Sandbox restrictions

During bootstrap, the sandbox denied HTTPS access to PyPI (WinError 10013) and the npm registry (EACCES). The project owner installed the dependencies outside the sandbox. The sandbox also denied PowerShell and tools access to some ancestor directories of the project path. Pytest reported a collection permission error and cache warnings in the workspace, and Node reported `EPERM` while resolving `E:\Users`. A temporary copy in the writable Windows temporary directory supported the isolated checks using the existing virtual environment and offline npm cache. The local Git repository was initialized, but the sandbox had denied creation of `.git/index.lock` during bootstrap.
