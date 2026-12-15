import Box from "@mui/material/Box";
import Link from "@mui/material/Link";
import Paper from "@mui/material/Paper";
import Typography from "@mui/material/Typography";

import type { BacktestResponse } from "../../api/contracts";
import { formatCount, formatDateRange } from "../../formatting";

export default function WeatherProvenance({
  result,
}: {
  result: BacktestResponse;
}) {
  const { policy, provenance, metrics } = result;
  const source = provenance.sources[0];
  const metadata = [
    ["Provider", source?.provider ?? "Unavailable"],
    ["Requested model", source?.requested_model.toUpperCase() ?? "Unavailable"],
    [
      "Confirmed model",
      source?.confirmed_model?.toUpperCase() ?? "Not confirmed",
    ],
    [
      "Requested location",
      policy.location.name +
        " (" +
        policy.location.latitude +
        ", " +
        policy.location.longitude +
        ")",
    ],
    [
      "Provider grid coordinates",
      source
        ? source.grid_latitude + ", " + source.grid_longitude
        : "Unavailable",
    ],
    [
      "Coverage period",
      formatDateRange(policy.coverage_start, policy.coverage_end),
    ],
    ["Local timezone", policy.location.timezone],
    [
      "Aggregation method",
      provenance.aggregation_method ===
      "local_civil_day_from_utc_hour_ending_precipitation"
        ? "Local civil day from UTC hour-ending precipitation"
        : provenance.aggregation_method,
    ],
    ["Hourly observations", formatCount(provenance.hourly_observation_count)],
    ["Daily observations", formatCount(metrics.total_observations)],
    [
      "Timezone database",
      provenance.timezone_database_version ?? "Unavailable",
    ],
  ];
  return (
    <Paper component="details" variant="outlined" sx={{ p: 1.75 }}>
      <Typography
        component="summary"
        variant="subtitle1"
        sx={{ cursor: "pointer" }}
      >
        Weather provenance
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
        {
          "ERA5 is gridded reanalysis. The provider\u2019s weather grid can differ from the exact insured location."
        }
      </Typography>
      <Box
        component="dl"
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", sm: "13em 1fr" },
          columnGap: 2,
          rowGap: 0.5,
        }}
      >
        {metadata.map(([label, value]) => (
          <Box key={label} sx={{ display: "contents" }}>
            <Typography component="dt" variant="body2" color="text.secondary">
              {label}
            </Typography>
            <Typography
              component="dd"
              variant="body2"
              sx={{ m: 0, overflowWrap: "anywhere" }}
            >
              {value}
            </Typography>
          </Box>
        ))}
      </Box>
      {provenance.sources.length > 0 && (
        <Box component="details" sx={{ my: 1.5 }}>
          <Typography
            component="summary"
            variant="body2"
            sx={{ cursor: "pointer" }}
          >
            Retrieval timestamps (UTC)
          </Typography>
          <Box component="ul" sx={{ pl: 2.5 }}>
            {provenance.sources.map((chunk) => (
              <Typography
                component="li"
                variant="caption"
                key={chunk.utc_start_date + chunk.endpoint}
              >
                {formatDateRange(chunk.utc_start_date, chunk.utc_end_date)}:{" "}
                {chunk.retrieved_at}
              </Typography>
            ))}
          </Box>
        </Box>
      )}
      <Typography variant="caption" color="text.secondary">
        Weather data:{" "}
        <Link href="https://open-meteo.com/en/docs/historical-weather-api">
          Open-Meteo
        </Link>{" "}
        and{" "}
        <Link href="https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels">
          Copernicus ERA5
        </Link>
        . Location search:{" "}
        <Link href="https://www.geonames.org/">GeoNames</Link> via Open-Meteo.
      </Typography>
    </Paper>
  );
}
