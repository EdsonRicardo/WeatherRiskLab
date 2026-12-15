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

The calculation returns the local date, a boolean trigger outcome, and two amounts in the policy currency. Gross and payable amounts are both zero for an untriggered observation. A triggered observation has a positive gross amount and may have zero payable amount. The payable amount never exceeds the gross amount. A future historical workflow will enforce at most one qualifying payout per policy and date. Annual triggered days will count all qualifying observations, including those after the cap has been reached. Annual gross payout will be the sum of daily gross payouts. Annual capped payout will be the sum of daily payable amounts.

## Completeness and validation

An observation carries a normalized local civil date, its location, a supported weather variable, and a compatible unit. Daily precipitation is measured in millimeters and must be finite and nonnegative. A zero measurement is valid. A missing observation or measurement raises `ValueError`. Location coordinates must be finite and within latitude and longitude bounds. The domain requires a non-empty timezone identifier. Weather ingestion validates the identifier through the IANA database and calculates midnight boundaries in UTC.

The insured day runs from local midnight to the next local midnight. Open-Meteo hourly precipitation is the total for the hour ending at each UTC timestamp. For civil-day boundaries `start` and `end`, the total includes hour-ending timestamps in `(start, end]`. A measurement ending exactly at midnight belongs to the day that ended. The duration between local midnights determines the required hours, including 23-hour and 25-hour days at daylight saving transitions. A repeated local hour represents two distinct UTC intervals.

Open-Meteo `precipitation` contains liquid and solid precipitation expressed in millimeters. ERA5 is a gridded reanalysis. The daily total is a Python `float` from `math.fsum` of the provider's validated hourly values. The calculation applies no extra rounding or tolerance at the policy threshold. Missing hours and boundaries that are ambiguous, nonexistent, or off the UTC hour grid invalidate the requested series.

Monetary amounts use nonnegative, finite `Decimal` values. Currency validation checks the three-letter uppercase format. ISO 4217 registry membership is outside that check. The fixed payout and the annual limit must both be positive. The amounts must use the same currency throughout a calculation. GBP amounts must be representable in whole pence. Sub-penny amounts are rejected without rounding. When the exact payable amount exceeds the supported `Decimal` precision, the calculation raises `ValueError`.

A complete year has one valid daily observation for every local calendar date, including February 29 in a leap year. The historical workflow will identify gaps and incomplete years and reject duplicate dates.

## Historical metrics

Use complete historical years for summary metrics, including complete years with zero triggers.

- Historical expected annual loss is the arithmetic mean of capped annual payouts.
- Historical burn rate is expected annual loss divided by the annual coverage limit.
- Annual trigger probability is the number of complete years with at least one triggered day divided by the number of complete years.
- Maximum annual payout is the largest capped annual payout in a complete year.

When there are no complete years, the historical summary metrics are undefined. These metrics describe historical estimates. Future losses and commercial insurance premiums fall outside their interpretation.
