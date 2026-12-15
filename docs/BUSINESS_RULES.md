# Business rules

## Excess Rainfall Insurance

| Setting | Default |
| --- | --- |
| Location | London, United Kingdom (51.5074, -0.1278) |
| Reference coverage period | January 1, 2000 through December 31, 2024, inclusive |
| Observation | Total daily precipitation in millimeters on the local calendar date |
| Timezone | Europe/London |
| Trigger | Daily precipitation strictly greater than 20 mm |
| Binary payout | GBP 10,000 per triggered day |
| Annual coverage limit | GBP 100,000 per local calendar year |

The reference values are configurable through the policy and its location, trigger, and payout. An observation must match the policy location and fall within the inclusive coverage period. Location equality compares all fields, including name, latitude, longitude, and timezone identifier. An observation outside the period is invalid and raises `ValueError`, including when its precipitation is below the threshold.

## Daily payout

A day at exactly 20 mm does not trigger. A triggered day earns the full fixed gross payout. Remaining annual coverage is the policy's annual limit minus the amount already paid for the observation's local calendar year. The payable amount is the lesser of the gross payout and the remaining annual coverage. A triggered day still has a gross payout when coverage is exhausted.

The caller supplies the annual state for the correct policy, updates its paid amount after applying the payable amount, and starts each new calendar year with a state whose paid amount is zero. A state from another year, in a different currency, or with paid amounts above the limit is invalid. The calculation raises `ValueError` for invalid inputs, including on days that would pay zero. It leaves all inputs unchanged.

The calculation returns the local date, a boolean trigger outcome, and two amounts in the policy currency. Gross and payable amounts are both zero for an untriggered observation. A triggered observation has a positive gross amount and may have zero payable amount. The payable amount never exceeds the gross amount. The backtest processes one observation per policy and date. Annual triggered days count all qualifying observations, including those after the cap has been reached. Positive payment days count the dates whose payable amount is greater than zero. Annual gross payout is the sum of daily gross payouts. Annual actual payout is the sum of daily payable amounts. Annual coverage is exhausted when the actual payout equals the annual coverage limit.

## Completeness and validation

An observation carries a normalized local civil date, its location, a supported weather variable, and a compatible unit. Daily precipitation is measured in millimeters and must be finite and nonnegative. A zero measurement is valid. A missing observation or measurement raises `ValueError`. Location coordinates must be finite and within latitude and longitude bounds. The domain requires a non-empty timezone identifier. Weather ingestion validates the identifier through the IANA database and finds the UTC hours belonging to each local date.

The insured day contains the UTC intervals whose interiors map to that local civil date. Open-Meteo hourly precipitation is the total for the hour ending at each UTC timestamp. For a contiguous civil day bounded by UTC instants `start` and `end`, the contributing hour-ending timestamps lie in `(start, end]`. A measurement ending exactly at the civil-day boundary belongs to the day that ended. When midnight is skipped, the day starts at its first existing local time. When midnight repeats, both occurrences contribute if the day remains contiguous. Spring and autumn transitions can produce 23-hour or 25-hour days.

Open-Meteo `precipitation` contains liquid and solid precipitation expressed in millimeters. ERA5 is a gridded reanalysis. The daily total is a Python `float` from `math.fsum` of the provider's validated hourly values. The calculation applies no extra rounding or tolerance at the policy threshold. Missing or duplicate hours, off-grid boundaries and transitions, skipped dates, and dates without a contiguous UTC representation invalidate the requested series.

Monetary amounts use nonnegative, finite `Decimal` values. Currency validation checks the three-letter uppercase format. ISO 4217 registry membership is outside that check. The fixed payout and the annual limit must both be positive. The amounts must use the same currency throughout a calculation. GBP amounts must be representable in whole pence. Sub-penny amounts are rejected without rounding. When the exact payable amount exceeds the supported `Decimal` precision, the calculation raises `ValueError`.

A complete year has one valid daily observation for every local calendar date, including February 29 in a leap year. A backtest requires policy coverage from January 1 through December 31 and observations for every date of the inclusive policy period. Empty, missing, duplicate, unordered, incompatible, and extra observations invalidate the entire run. Policies may also be configured with partial-year coverage for daily evaluation.

## Historical metrics

The backtest reports total observations, triggered days, positive payment days, gross payout, actual payout, and counts of analyzed years and years with exhausted coverage. All complete years are included in denominators, including years with zero triggers.

- Historical expected annual loss is total actual payout divided by the number of analyzed years.
- Historical burn rate is total actual payout divided by the product of analyzed years and the annual coverage limit.
- Annual trigger probability is the number of years with at least one triggered day divided by the number of analyzed years.
- Maximum annual payout is the largest actual annual payout.
- Annual coverage exhaustion frequency is the number of years with exhausted coverage divided by the number of analyzed years.
- Empirical return period is the number of analyzed years divided by the number of years with a trigger. Its unit is years. Its value is `None` when no year triggered.

Historical monetary totals are exact `Money` amounts. The v1 HTTP contract accepts GBP policies and transports monetary and statistical decimal values as strings. See the [REST API guide](REST_API.md) for transport limits and output units. Expected annual loss is a `Decimal` in the policy currency and may include fractional minor currency units. Each derived division is computed from exact totals and counts at 34 significant digits with `ROUND_HALF_EVEN`. Dimensionless ratios are fractions. A burn rate of `0.40` represents 40%.

An empty period produces a validation error. These metrics are empirical estimates for the years analyzed. Guarantees of future losses and commercial premium calculations are outside their interpretation.
