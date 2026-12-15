# ADR 0006: Plan historical civil days from UTC hourly intervals

## Status

Accepted for the Sprint 5 hotfix. Revises the civil-day boundary rule in [ADR 0002](0002-local-civil-day-weather-history.md).

## Decision

Open-Meteo hourly precipitation at timestamp `t` is the total accumulated in the preceding UTC hour. Assign the interval to the civil date containing its interior. Check the local date and offset at the UTC hour start and at the final representable instant before the next UTC hour. This preserves the hour-ending convention. For civil-day limits `start` and `end` on the UTC grid, attach timestamps in `(start, end]` to that day.

Scan a UTC window padded around the requested dates to cover all IANA UTC offsets and detect dates that reappear. A day may begin after a nonexistent midnight or include a repeated midnight. Each requested date must occupy one nonempty consecutive slice and all slices must form one chronological, dense series. Reject fractional-hour offsets or transitions affecting the series, skipped dates, and disjoint or out-of-order dates. Never assign a partial hour or invent a reading.

The immutable plan stores the query's timezone and inclusive dates, the first UTC hour-ending timestamp, and the exclusive cumulative hour offset for each date. The last hour and total count are derived. The HTTP boundary validates request limits and timezone before admission, then creates the plan in a bounded operation worker before any upstream call. The internal query carries that plan through the existing provider port. Query equality still identifies the location, dates, and variable. An adapter invoked directly creates a plan if its query does not carry one. The shared worker retains the caller's capacity permit during cancellation until synchronous work finishes. A deadline can cancel the await but cannot forcibly interrupt a running thread.

Open-Meteo requests continue to use sequential, disjoint UTC chunks of up to 366 dates. Validate every returned timestamp and amount before trimming any extra edge hours. The final UTC window comes from the plan and includes both endpoint timestamps that contribute. The plan slices the dense validated series once per day. Sum each slice with `math.fsum` and keep requested locations and source provenance unchanged.

## Verification and limitations

The UTC endpoint checks assume two offset transitions do not occur within one UTC hour. An offline audit of explicit transitions since the ERA5 archive's 1940 start in the installed IANA `2026f` release (Python `tzdata 2026.6`, 598 zones and aliases) found a minimum separation of 597,600 seconds. Recheck this assumption when changing the timezone database. The runtime uses public `zoneinfo` operations and records the database version when available.

Offline regression cases cover Fortaleza, Sao Paulo, Havana, London, New York, Tokyo, Kolkata, Lord Howe, Apia, and a non-contiguous date in Antarctica/Casey. Fortaleza and London each produce 9,132 days over 2000 through 2024. Their plans contain 219,169 and 219,168 contributing hours, respectively. Earlier tests that rejected Havana's nonexistent and repeated midnights now verify the exact supported aggregation. The upstream deadline test now starts the timeout after the provider is reached so it still isolates upstream cancellation. Separate tests cover planning cancellation and timeouts.

The REST envelope is unchanged. The dashboard renders recognized validation messages and field details as plain text and uses safe fallbacks for other errors.
