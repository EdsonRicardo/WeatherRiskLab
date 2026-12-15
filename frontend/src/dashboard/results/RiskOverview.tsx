import Box from "@mui/material/Box";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import Tooltip from "@mui/material/Tooltip";
import Typography from "@mui/material/Typography";

import type { HistoricalMetrics } from "../../api/contracts";
import {
  formatCount,
  formatGbp,
  formatPercent,
  roundDecimal,
} from "../../formatting";

function magnitude(value: string): string {
  return value.replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
}

export default function RiskOverview({
  metrics,
}: {
  metrics: HistoricalMetrics;
}) {
  const loss = metrics.expected_annual_loss.amount;
  const compactLoss = roundDecimal(loss, 4);
  const lossLabel =
    (magnitude(loss) === compactLoss ? "" : "\u2248 ") + formatGbp(compactLoss);
  const primary = [
    [
      "Expected annual loss",
      lossLabel,
      "Mean yearly payout",
      "Mean annual actual payout. Exact: " + formatGbp(loss),
    ],
    [
      "Historical burn rate",
      formatPercent(metrics.historical_burn_rate),
      "Expected loss / annual limit",
      "Mean annual payout divided by the annual limit. Exact fraction: " +
        metrics.historical_burn_rate,
    ],
    [
      "Annual trigger probability",
      formatPercent(metrics.annual_trigger_probability),
      "Years with a triggered day",
      "Share of covered years with a triggered day. Exact fraction: " +
        metrics.annual_trigger_probability,
    ],
    [
      "Maximum annual payout",
      formatGbp(metrics.maximum_annual_payout.amount),
      "Highest actual yearly payout",
      "Highest actual payout in an observed calendar year.",
    ],
  ];
  const secondary = [
    ["Total gross payout", formatGbp(metrics.total_gross_payout.amount)],
    ["Total actual payout", formatGbp(metrics.total_actual_payout.amount)],
    ["Triggered days", formatCount(metrics.total_triggered_days)],
    ["Positive payable days", formatCount(metrics.total_positive_payable_days)],
    ["Years analyzed", formatCount(metrics.years_analyzed)],
    [
      "Years with exhausted coverage",
      formatCount(metrics.years_with_exhausted_coverage),
    ],
    [
      "Coverage exhaustion frequency",
      formatPercent(metrics.annual_coverage_exhaustion_frequency),
    ],
    [
      "Empirical return period",
      metrics.empirical_return_period === null
        ? "\u2014"
        : roundDecimal(metrics.empirical_return_period, 2) + " years",
    ],
  ];

  return (
    <Stack spacing={1.5}>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "1fr 1fr",
            xl: "repeat(4, minmax(0, 1fr))",
          },
          gap: 1.5,
        }}
      >
        {primary.map(([label, value, caption, explanation]) => (
          <Paper key={label} variant="outlined" sx={{ p: 1.5, minWidth: 0 }}>
            <Tooltip title={explanation} describeChild>
              <Typography variant="caption" color="text.secondary" tabIndex={0}>
                {label}
              </Typography>
            </Tooltip>
            <Typography
              variant="h6"
              color="primary.main"
              sx={{
                mt: 0.4,
                fontSize: { xs: "1.25rem", md: "1.625rem", lg: "1.75rem" },
                fontWeight: 700,
                lineHeight: 1.15,
                fontVariantNumeric: "tabular-nums",
                overflowWrap: "anywhere",
              }}
            >
              {value}
            </Typography>
            <Typography
              variant="caption"
              component="p"
              color="text.secondary"
              sx={{ mt: 0.45 }}
            >
              {caption}
            </Typography>
          </Paper>
        ))}
      </Box>
      <Paper variant="outlined" sx={{ p: 1.5 }}>
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: {
              xs: "1fr 1fr",
              md: "repeat(4, minmax(0, 1fr))",
            },
            gap: 1.5,
          }}
        >
          {secondary.map(([label, value]) => (
            <Box key={label} sx={{ minWidth: 0 }}>
              <Typography variant="caption" color="text.secondary">
                {label}
              </Typography>
              <Typography
                variant="body2"
                fontWeight={650}
                title={
                  label === "Empirical return period"
                    ? metrics.empirical_return_period === null
                      ? "No triggered years"
                      : metrics.empirical_return_period + " years"
                    : label === "Coverage exhaustion frequency"
                      ? "Exact fraction: " +
                        metrics.annual_coverage_exhaustion_frequency
                      : undefined
                }
                sx={{ overflowWrap: "anywhere" }}
              >
                {value}
              </Typography>
            </Box>
          ))}
        </Box>
      </Paper>
    </Stack>
  );
}
