# Requirements

## Product

- Retrieve hourly ERA5 precipitation from the Open-Meteo Historical Weather API and aggregate it into complete local civil days. Preserve the requested location and record the source and aggregation metadata. Support hour-aligned historical DST transitions that skip or repeat midnight. Reject incomplete or inconsistent series, fractional-hour configurations, skipped dates, and non-contiguous civil-day sequences.
- Configure an Excess Rainfall Insurance policy and calculate its daily trigger outcome, gross payout, and payable amount from a valid observation and caller-supplied annual coverage state.
- Backtest the policy for complete calendar years using the [business rules](BUSINESS_RULES.md). Support preloaded observations and history retrieved through the weather provider port.
- Report annual observed days, triggered days, positive payment days, gross and actual payouts, and whether coverage was exhausted.
- Report historical totals, expected annual loss, burn rate, annual trigger probability, maximum annual payout, coverage exhaustion count and frequency, and empirical return period.
- Reject incomplete or inconsistent daily series. Label synthetic data wherever it is used.
- Expose process health, location search, daily weather history, and historical backtests through the versioned REST API. Include weather provenance in weather-backed responses.
- Enforce the [REST API contract](REST_API.md), including input limits, GBP v1 amounts, decimal-string output, and stable error codes.
- Let users select a location, configure a policy, and submit a historical backtest in an English-language dashboard.
- Display the effective policy, historical risk metrics, annual results, and provenance. Use the daily weather history from the same backtest execution for the precipitation chart.
- Supply the exact London demonstration policy as a user-initiated preset and distinguish a previous run from edits to the current draft.

## Engineering

- Maintain the documented hexagonal dependency direction and deterministic business calculations.
- Keep local installation, startup, and automated checks usable in Windows PowerShell 5.1.
- Validate the backend with Python 3.13.17 and use project-local frontend tooling.
- Deliver the versioned health endpoint and minimal React UI in Sprint 0.
