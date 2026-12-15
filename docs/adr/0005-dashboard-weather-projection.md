# ADR 0005: Risk dashboard and daily weather projection

## Status

Accepted for Sprint 5.

## Decision

Build a React dashboard with Material UI and selectively imported ECharts components. React hooks keep the policy draft, location search, active request, and last successful backtest separate. The frontend maintains TypeScript representations of the v1 OpenAPI contracts and submits complete-year policies to the API for calculation. The only preference stored locally is the theme.

The London demonstration preset exactly matches the existing reference policy for London, United Kingdom (51.5074, -0.1278, Europe/London), from 2000-01-01 to 2024-12-31. It uses daily precipitation strictly greater than 20 mm, a GBP 10,000.00 binary payout, and a GBP 100,000.00 annual limit. Loading the preset populates the draft without calling either API. Other locations come from the geocoding endpoint.

The dashboard requests `POST /api/v1/backtests?include_weather_history=true`. The API projects daily dates, values, and unit from the existing `BacktestRun.history`. The default response is the summary and provenance. Charts use the original civil dates and the threshold from the effective policy. They preserve the full series and distinguish strictly above-threshold readings from insurance payments. The weather chart supports horizontal panning, zoom, and reset.

Exact GBP and statistical values remain decimal strings. Numeric ordering uses integer pence. Percentage labels shift decimal digits, and a compact expected annual loss display retains access to the exact amount. Chart coordinates are numeric projections. The dashboard reads historical metrics from the API. The coverage utilization chart computes only the displayed ratio from exact payout and limit amounts.

The API client cancels superseded location searches and uses browser deadlines of 15 seconds for search and 80 seconds for backtesting. The run state prevents duplicate submissions, records a policy snapshot, and ignores superseded completions. A failed request leaves the previous successful result available. Editing the draft labels a mismatched result as a previous run. Browser cancellation ends the wait, while a server operation already in progress can still finish.

Charts initialize when their results are available, update when their options change, and resize through `ResizeObserver`. Each chart disposes its instance and disconnects its observer on cleanup. A theme change reinitializes charts with the new palette and may reset zoom.

## Consequences

The dashboard uses a single historical collection for its financial and daily precipitation views. The opt-in response is larger because it contains one point per day. If a backend returns the summary without the projection, the dashboard displays the financial results and marks precipitation unavailable. Historical values describe the observed period. Precipitation comes from ERA5 reanalysis and may represent a grid cell away from the insured location.
