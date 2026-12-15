# REST API

Start the backend from the repository root in PowerShell.

```powershell
.\scripts\start-backend.ps1
```

Open Swagger UI at `http://127.0.0.1:8000/docs`. The OpenAPI document is available at `/openapi.json`. Request schemas, success responses, and error envelopes use the same DTOs as the API. All paths below use the `/api/v1` prefix.

| Method and path | Request | Success response |
| --- | --- | --- |
| `GET /health` | None | `{"status":"ok"}` |
| `GET /locations/search` | `q`, optional `limit` and `country_code` | Provider name and ordered location matches. A successful search without matches returns `{"provider":"open-meteo","results":[]}`. |
| `GET /weather/history` | `name`, `latitude`, `longitude`, `timezone`, `start_date`, `end_date`, optional `variable` | Requested query, unit, ordered daily observations, and provenance. |
| `POST /backtests` | Policy configuration in JSON and optional boolean query parameter `include_weather_history` | Effective policy, annual results, historical metrics, and provenance. The daily weather projection is included when requested. |

The health route checks the API process. Location results supply a nested `location` with a name, WGS84 coordinates and an IANA timezone. A provider identifier is separate from the location. Country, country code and administration levels 1 through 4 are present as strings or null. The lookup requests English names where the provider has a translation.

## Examples

```http
GET /api/v1/locations/search?q=London&limit=5&country_code=GB
GET /api/v1/weather/history?name=London&latitude=51.5074&longitude=-0.1278&timezone=Europe%2FLondon&start_date=2024-02-28&end_date=2024-03-01
```

A `POST /api/v1/backtests` request for one complete year:

```json
{
  "location": {
    "name": "London, United Kingdom",
    "latitude": 51.5074,
    "longitude": -0.1278,
    "timezone": "Europe/London"
  },
  "coverage_start": "2024-01-01",
  "coverage_end": "2024-12-31",
  "trigger": {
    "variable": "daily_precipitation",
    "operator": "greater_than",
    "threshold": 20
  },
  "payout": {"strategy": "binary", "amount": "10000.00", "currency": "GBP"},
  "annual_coverage_limit": {"amount": "100000.00", "currency": "GBP"}
}
```

The following excerpt illustrates a synthetic result with three triggered days. See the OpenAPI schema for the complete response.

```json
{
  "annual_results": [{
    "year": 2024,
    "observed_days": 366,
    "triggered_days": 3,
    "positive_payable_days": 3,
    "gross_payout": {"amount": "30000.00", "currency": "GBP"},
    "actual_payout": {"amount": "30000.00", "currency": "GBP"},
    "annual_coverage_limit": {"amount": "100000.00", "currency": "GBP"},
    "coverage_exhausted": false
  }],
  "metrics": {
    "expected_annual_loss": {"amount": "30000", "currency": "GBP"},
    "historical_burn_rate": "0.3",
    "annual_trigger_probability": "1",
    "empirical_return_period": "1"
  }
}
```

Both weather-backed responses include provenance with the aggregation method, contributing hourly count, timezone database version when available, and source records per UTC chunk. Each source records the requested and explicitly confirmed model separately. Its grid coordinates can differ from the requested location. `value` in a weather observation is a numeric daily precipitation total in millimeters for the indicated civil date.

## Daily weather projection

Send `POST /api/v1/backtests?include_weather_history=true` with the same policy body to receive an additional `weather_history` object. It contains the unit `mm` and an ordered `observations` array whose items contain a civil ISO `date` and numeric `value`. This excerpt illustrates the shape with synthetic data.

```json
{
  "weather_history": {
    "unit": "mm",
    "observations": [{"date": "2024-02-29", "value": 8.2}]
  }
}
```

The projection comes from the exact weather history used in that execution. The provider is invoked once for the backtest. Omit the parameter or pass `false` for the summary response without the `weather_history` property. The existing nullable source and metric fields are preserved in both forms. A synthetic 25-year contract sample with 9,132 daily points measured 8,478 bytes for the summary and 328,147 bytes with the projection before compression. The size of a real response depends on its values and source metadata.

## JSON and validation

- Policy amounts are JSON strings in GBP with up to two decimal places and no sign or exponent. Each must be between `0.01` and `1000000000.00` inclusive. Exact GBP output is a string with two decimal places. Aggregate values can exceed the input ceiling.
- Expected annual loss is associated with a currency and preserves fractional pence. Its amount and dimensionless ratios are fixed-point decimal strings with their computed precision. A ratio of `"0.40"` represents 40%. The empirical return period is in years and is null if no year triggered. Serialization preserves the 34-significant-digit domain result without another rounding step.
- Civil dates are ISO 8601 `YYYY-MM-DD`. UTC source timestamps have a `Z` suffix. Enumerated inputs use `daily_precipitation`, `greater_than`, `binary`, and `GBP` in their respective fields. Thresholds and coordinates are finite JSON numbers in a backtest request. The threshold is nonnegative and uses millimeters. Unknown input fields and repeated scalar query parameters are rejected.
- Location names contain 1 to 120 characters after trimming. The IANA timezone identifier has at most 128 characters. Latitude is within ?90 to 90 and longitude within ?180 to 180, inclusive.
- Search accepts 2 to 100 characters after trimming, a result limit of 1 to 20 (default 10), and an optional uppercase two-letter country code.
- Weather history allows up to 9,150 inclusive civil dates. Backtesting requires complete calendar years and allows up to 25 years. The end date must precede the current civil date at the requested location. UTC input hours must fall within the archive. Civil dates must each occupy consecutive whole UTC hours. An hour-aligned transition can skip or repeat midnight. Fractional-hour boundaries or transitions, skipped dates, and disjoint date ranges within UTC are rejected with `invalid_weather_period` before any upstream request. A past date does not guarantee ERA5 availability. The provider normally publishes ERA5 with a lag. A missing hour invalidates the entire result.
- The backtest request body is limited to 16 KiB of received bytes before JSON parsing. The limit applies even when the request omits or misstates `Content-Length`.

## Error responses

Errors use the following shape. Provider and internal diagnostics are kept out of the response body.

```json
{
  "error": {
    "code": "invalid_backtest_period",
    "message": "Backtesting requires complete calendar years.",
    "details": []
  }
}
```

| Status | Codes | Meaning |
| --- | --- | --- |
| 400 | `malformed_json`, `ambiguous_query` | Invalid JSON or repeated scalar query keys. |
| 413 | `body_too_large` | The request body exceeds 16 KiB. |
| 422 | `validation_error`, `unsupported_parameter`, `invalid_period`, `invalid_backtest_period`, `period_too_long`, `invalid_timezone`, `invalid_weather_period` | Invalid request parameters or unsupported coverage. Validation details identify fields and issue codes when available. An unsupported civil-date configuration can supply an actionable top-level message with an empty detail list. |
| 502 | `upstream_connection`, `upstream_invalid_data`, `upstream_unavailable` | Connection failure, malformed or incomplete provider data, or an upstream HTTP failure. |
| 503 | `upstream_rate_limited`, `service_busy` | Upstream rate limiting or local capacity exhaustion. |
| 504 | `upstream_timeout`, `operation_timeout` | A provider timeout or expired API operation budget. |
| 500 | `internal_error` | Unexpected internal failure. |

A validated `Retry-After` may be forwarded from a provider's 429 or 503 response as nonnegative seconds within the signed 32-bit range or as a UTC HTTP date. Geocoding can retry connection errors, timeouts, 500 and 503 once. Weather retrieval applies the existing per-chunk retry policy. Both honor a 503 retry delay of up to two seconds and avoid automatic retry on 429.

## Lifecycle and duration

One outbound HTTPX client with eight maximum connections and four keepalive connections is opened and closed with the application. Weather history and backtesting share four operation permits per process. When all four are in use, admission waits up to 250 ms before returning `503 service_busy`.

The 60-second weather operation budget starts after admission and includes civil-day planning, provider I/O, retries, result assembly, backtesting when applicable, and response DTO construction. The 12-second geocoding budget covers provider I/O, retries, and response DTO construction. Both budgets exclude request intake, input preflight validation, and final response serialization and transfer. HTTPX timeouts also apply to individual requests.

The API propagates task cancellation through asynchronous provider I/O. If civil-day planning or backtesting is already running in a thread, the request retains its permit until that worker finishes. A deadline cannot forcibly interrupt synchronous Python running in a thread, so a 504 may arrive after the budget while the worker finishes. A client disconnect can be noticed later than the time it occurs. The API does not return partial history, partial backtests, or speculative estimates for missing data.

Local development CORS permits `http://localhost:5173` and `http://127.0.0.1:5173`, GET and POST requests with preflight support, and the `Content-Type` request header. The `Retry-After` response header is exposed to browsers. Browser credentials are disabled.

## Live smoke test and attribution

With the backend running in one terminal, use the following command in another. It submits one London reference backtest and reports the HTTP status, validated response, effective policy, annual and historical results, provenance, and end-to-end duration.

```powershell
& .\.venv\Scripts\python.exe .\scripts\smoke_api.py
```

Location data comes from Open-Meteo's geocoding API and is based on GeoNames. Historical precipitation uses ERA5 reanalysis exposed by Open-Meteo and aggregated into civil days by Weather Risk Lab. Use these public endpoints for the educational non-commercial project and retain source attribution when sharing derived data.

- [Open-Meteo geocoding and GeoNames attribution](https://open-meteo.com/en/docs/geocoding-api#attribution)
- [Open-Meteo terms and data license](https://open-meteo.com/en/terms)
- [ERA5 hourly data and Copernicus Climate Change Service attribution](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels)
