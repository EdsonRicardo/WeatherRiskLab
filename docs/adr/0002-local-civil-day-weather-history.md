# ADR 0002: Aggregate UTC hourly precipitation into local civil days

## Status

Accepted for Sprint 2. [ADR 0006](0006-historical-civil-day-transitions.md) revises the civil-day boundary decision and preserves the UTC retrieval and precipitation semantics described here.

## Context

Insurance applies the precipitation threshold to each civil day at the insured location. The Open-Meteo daily endpoint uses a fixed UTC offset determined at request time and aggregates in 24-hour windows. A civil day in London can be 23 or 25 hours on a daylight saving transition.

## Decision

Retrieve hourly `precipitation` from the Open-Meteo Historical Weather API with explicit `models=era5`, `cell_selection=land`, ISO 8601 timestamps in GMT, and units of millimeters. ERA5 is a gridded reanalysis based on observations and modeling. Its precipitation combines liquid and solid precipitation, including the water equivalent of snowfall.

Resolve the requested location's civil midnights with Python `zoneinfo`. For a day whose UTC boundaries are `start` and `end`, include the hour-ending measurements in `(start, end]`. Validate the full sequence of hourly UTC timestamps before aggregating. Preserve each occurrence of a repeated local hour by its distinct UTC timestamp. Reject ambiguous, nonexistent, and non-hour-aligned midnight boundaries. Aggregate validated binary floating-point measurements with `math.fsum` without extra rounding or threshold tolerance.

Request up to 366 consecutive UTC dates per chunk, sequentially with disjoint date ranges. The first and last requests include full UTC dates. Trim outer hours from these requests after validation so the aggregation consumes exactly the civil-day period. Treat changed grid metadata, malformed data, and missing values as failures of the entire query.

The application owns the asynchronous provider protocol. The adapter uses a caller-managed HTTPX client with 5-second connect, write, and pool timeouts and a 30-second read timeout. Connection errors, timeouts, HTTP 500, and HTTP 503 are eligible for at most one retry per chunk. Wait one second by default. For 503, honor a valid `Retry-After` up to two seconds and return the error if it asks for a longer delay. For 429, return the rate limit and any `Retry-After` to the caller. Invalid requests and invalid response data fail on the first attempt. Cancellation propagates to the caller.

## Consequences

- The domain receives a complete series of daily observations bearing the original requested location. Source metadata records returned grid coordinates independently and distinguishes the requested ERA5 model from any explicit confirmation in the response.
- The history records the IANA database release when the selected system database exposes a version in `tzdata.zi` or when Python uses the bundled `tzdata` package. `tzdata` supplies the database on Windows when the system has no IANA database.
- The optional live smoke test checks the London reference period of 2000-01-01 through 2024-12-31 with 9,132 civil days and 219,168 contributing hourly values. The ordinary test suite uses synthetic HTTP responses.
- The project uses the free, non-commercial Open-Meteo endpoint for educational work. Attribute Open-Meteo and the underlying Copernicus Climate Change Service ERA5 data when sharing derived data, link the applicable licenses, and identify the civil-day aggregation as a modification. [Open-Meteo terms](https://open-meteo.com/en/terms) ? [Open-Meteo attribution and license](https://open-meteo.com/en/license) ? [Copernicus ERA5 dataset](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels)

## Live integration result

The project owner ran the live smoke test successfully against Open-Meteo for London, United Kingdom, from 2000-01-01 through 2024-12-31 using ERA5 hourly precipitation and local civil-day aggregation.

| Metric | Observed result |
| --- | ---: |
| HTTP requests | 25 |
| Contributing hourly observations | 219,168 |
| Daily observations | 9,132 |
| Total precipitation | 16,823.3 mm |
| IANA timezone database version | 2026f |
| Elapsed time | 6.76 seconds |

[Open-Meteo Historical Weather API contract](https://open-meteo.com/en/docs/historical-weather-api)
