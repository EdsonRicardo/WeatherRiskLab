# Requirements

## Product

- Retrieve hourly ERA5 precipitation from the Open-Meteo Historical Weather API and aggregate it into complete local civil days. Preserve the requested location and record the source and aggregation metadata. Reject incomplete or inconsistent series.
- Configure an Excess Rainfall Insurance policy and calculate its daily trigger outcome, gross payout, and payable amount from a valid observation and caller-supplied annual coverage state.
- Backtest the policy using the [business rules](BUSINESS_RULES.md).
- Report annual triggered days, gross payout, and capped payout, plus historical expected annual loss, historical burn rate, annual trigger probability, and maximum annual payout.
- Identify missing observations and the years excluded from historical estimates. Label synthetic data wherever it is used.
- Expose the calculations through a REST API and an English-language web interface as scheduled in the [roadmap](ROADMAP.md).

## Engineering

- Maintain the documented hexagonal dependency direction and deterministic business calculations.
- Keep local installation, startup, and automated checks usable in Windows PowerShell 5.1.
- Validate the backend with Python 3.13.17 and use project-local frontend tooling.
- Deliver the versioned health endpoint and minimal React UI in Sprint 0.
