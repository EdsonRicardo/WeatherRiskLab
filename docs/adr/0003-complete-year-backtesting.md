# ADR 0003: Complete-year backtesting and monetary precision

## Status

Accepted for Sprint 3.

## Context

Comparing annual payouts requires complete and consistently defined exposure periods. The daily payout engine accepts policies with arbitrary inclusive coverage dates and an explicit annual coverage state. Historical metrics need divisions that can produce fractional minor currency units.

## Decision

The domain backtest accepts a policy and a single-pass iterable of ordered daily observations. It requires policy coverage from January 1 through December 31 and exactly one observation per local date in the entire period. A gap, duplicate, unordered date, incompatible observation, or additional record invalidates the entire run. This restriction applies to backtesting. A partial-year policy can still be used for daily evaluation.

The engine invokes the existing daily calculator, accumulates gross and actual amounts separately, and starts each calendar year with a zero paid balance. It counts triggered days independently of days with positive payments. An actual annual payout equal to the coverage limit marks that year as exhausted. The result retains chronological annual aggregates and historical metrics. Future dashboard work may add optional daily results for visualization and auditing.

Annual and historical monetary totals use exact `Money` amounts. Decimal addition uses an explicit context sized from the operands and traps inexact results. Derived metrics use isolated contexts with 34 significant digits and `ROUND_HALF_EVEN`. Burn rate uses total actual payout and the exact product of the coverage limit and the number of years. Return period uses the exact counts of analyzed and triggered years. Each quotient is rounded once, independently of other derived results. If a calculation exceeds the supported Decimal range, it fails explicitly. Expected annual loss is a `Decimal` in the policy currency, including when it contains fractional minor units. Dimensionless metrics are expressed as fractions.

The application derives a weather query from the policy and checks the period before invoking `WeatherDataProvider`. A separate entry point validates preloaded `WeatherHistory` against the policy and invokes the same domain engine. Provider failures propagate from the application.

## Consequences

The domain can backtest data from any source that satisfies the daily observation contract. Zero-trigger years contribute to the denominators. The domain result uses memory proportional to the number of years. The opt-in London smoke script exercises provider retrieval and the preloaded-history path and reports both timings with the source metadata.
