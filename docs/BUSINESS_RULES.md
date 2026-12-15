# Business rules

## Excess Rainfall Insurance

| Setting | Default |
| --- | --- |
| Location | London, United Kingdom |
| Historical period | January 1, 2000 through December 31, 2024, inclusive |
| Observation | Total daily precipitation in millimeters on the local calendar date |
| Timezone | Europe/London |
| Trigger | Daily precipitation strictly greater than 20 mm |
| Binary payout | GBP 10,000 per triggered day |
| Annual coverage limit | GBP 100,000 per local calendar year |

A day at exactly 20 mm does not trigger. Each triggered day earns the full fixed payout. Annual triggered days count all qualifying observations, including days after the cap has been reached. Annual gross payout is triggered days multiplied by the fixed daily payout. Annual capped payout is the lesser of gross payout and the annual coverage limit.

## Completeness and validation

A complete year has one valid daily observation for every local calendar date, including February 29 in a leap year. Validate date ordering and bounds, timezone, precipitation units, nonnegative finite precipitation, and a positive annual coverage limit. Identify gaps and incomplete years explicitly. Missing precipitation remains missing. Reject duplicate dates as invalid input. Use `Decimal` for monetary amounts.

## Historical metrics

Use complete historical years for summary metrics, including complete years with zero triggers.

- Historical expected annual loss is the arithmetic mean of capped annual payouts.
- Historical burn rate is expected annual loss divided by the annual coverage limit.
- Annual trigger probability is the number of complete years with at least one triggered day divided by the number of complete years.
- Maximum annual payout is the largest capped annual payout in a complete year.

When there are no complete years, the historical summary metrics are undefined. These metrics describe historical estimates. Future losses and commercial insurance premiums fall outside their interpretation.
