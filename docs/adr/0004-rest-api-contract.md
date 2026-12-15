# ADR 0004: Versioned REST API for weather history and backtesting

## Status

Accepted for Sprint 4.

## Decision

Expose process health, location search, weather history, and backtesting under `/api/v1` with explicit request and response schemas. Keep financial calculations, annual coverage rules, and the provider ports outside the API. The backtest application service returns a `BacktestRun` containing the policy, the result, and the same history used for the calculation. The public backtest response projects the annual aggregates, metrics, and provenance.

The HTTP boundary supports GBP only and uses strings for money and statistical decimals. Exact GBP amounts use two decimal places. Expected annual loss keeps fractional pence, and the statistical values preserve the output of the 34-significant-digit calculation. The API uses one error envelope and maps provider failure categories to stable public status codes. An upstream rate limit maps to 503 because the provider's quota governs that failure. A safe `Retry-After` may accompany upstream rate limits or service unavailability.

The application owns one outbound HTTPX client pool for its lifetime. Weather history and backtesting share a four-operation limit per process. The backtest calculation runs off the event loop in a thread, and an operation retains its permit until that thread finishes even if the request is cancelled or exceeds its deadline. See the [REST API guide](../REST_API.md) for the precise duration and validation rules.

## Consequences

The API can reject requests that exceed HTTP limits while Python callers retain the broader domain and application interfaces. Source metadata preserves the requested location, the provider grid coordinates, the requested model, and any explicit model confirmation. A future dashboard projection can reuse `BacktestRun.history` for daily precipitation within the same application run. The v1 endpoints expose annual results and a separate precipitation history. They do not expose daily payout details or persist backtests. The duration of a live backtest depends on the data provider.
