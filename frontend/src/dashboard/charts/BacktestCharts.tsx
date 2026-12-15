import { useMemo } from "react";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import type { BacktestResponse } from "../../api/contracts";
import { DETAIL_SEPARATOR, formatCount, formatPercent } from "../../formatting";
import Chart from "./Chart";
import {
  annualPayoutOption,
  eventDaysOption,
  precipitationOption,
  probabilityOption,
  triggerYearCounts,
  utilizationOption,
} from "./chartOptions";

export default function BacktestCharts({
  result,
}: {
  result: BacktestResponse;
}) {
  const theme = useTheme();
  const options = useMemo(() => {
    const colors = {
      text: theme.palette.text.primary,
      muted: theme.palette.text.secondary,
      grid: theme.palette.divider,
      surface: theme.palette.background.paper,
      actual: theme.palette.primary.main,
      gross: theme.palette.secondary.main,
      threshold: theme.palette.warning.main,
    };
    const rows = result.annual_results;
    const observations = result.weather_history?.observations;
    const yearCounts = triggerYearCounts(rows);
    return {
      yearCounts,
      payouts: annualPayoutOption(rows, colors),
      eventDays: eventDaysOption(rows, colors),
      probability: probabilityOption(yearCounts, colors),
      utilization: utilizationOption(rows, colors),
      precipitation: observations?.length
        ? precipitationOption(
            observations,
            result.policy.trigger.threshold,
            colors,
          )
        : null,
    };
  }, [result, theme]);

  return (
    <Stack spacing={2}>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "minmax(0, 1fr)",
            md: "minmax(0, 1fr) minmax(13rem, 26%)",
          },
          gap: 2,
        }}
      >
        <Chart
          title="Annual payouts"
          subtitle={
            "GBP" +
            DETAIL_SEPARATOR +
            "Gross and actual payouts by coverage year"
          }
          option={options.payouts}
        />
        <Chart
          title="Annual trigger probability"
          subtitle="Observed coverage years"
          centerLabel={formatPercent(result.metrics.annual_trigger_probability)}
          option={options.probability}
          height={155}
        >
          <Box component="ul" sx={{ listStyle: "none", m: 0, mt: 0.5, p: 0 }}>
            {[
              {
                label: "Years with a trigger",
                count: options.yearCounts.triggered,
                color: "primary.main",
              },
              {
                label: "Years without a trigger",
                count: options.yearCounts.untriggered,
                color: "secondary.main",
              },
            ].map(({ label, count, color }) => (
              <Stack
                key={label}
                component="li"
                direction="row"
                alignItems="center"
                spacing={0.75}
              >
                <Box
                  aria-hidden="true"
                  sx={{
                    flex: "0 0 0.55rem",
                    height: "0.55rem",
                    borderRadius: "50%",
                    bgcolor: color,
                  }}
                />
                <Typography
                  variant="caption"
                  sx={{ flexGrow: 1 }}
                  color="text.secondary"
                >
                  {label}
                </Typography>
                <Typography variant="caption" fontWeight={700}>
                  {formatCount(count)}
                </Typography>
              </Stack>
            ))}
          </Box>
        </Chart>
      </Box>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "minmax(0, 1fr)",
            md: "repeat(2, minmax(0, 1fr))",
          },
          gap: 2,
        }}
      >
        <Chart
          title="Annual event days"
          subtitle="Days per coverage year"
          option={options.eventDays}
        />
        <Chart
          title="Annual coverage utilization"
          subtitle="Actual payout as a share of the annual limit"
          option={options.utilization}
        />
      </Box>
      {options.precipitation ? (
        <Chart
          title="Daily precipitation"
          subtitle={
            "mm" +
            DETAIL_SEPARATOR +
            "Above-threshold observations show weather trigger exceedance. Payments remain subject to the annual limit."
          }
          option={options.precipitation}
          height={304}
          zoomable
        />
      ) : (
        <Alert severity="info">
          Daily precipitation is unavailable for this backtest.
        </Alert>
      )}
    </Stack>
  );
}
