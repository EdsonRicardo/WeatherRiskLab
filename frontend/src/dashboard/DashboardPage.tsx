import { lazy, Suspense, useState } from "react";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import type { PaletteMode } from "@mui/material/styles";

import { DETAIL_SEPARATOR, formatDateRange, formatGbp } from "../formatting";
import PolicyForm from "./policy/PolicyForm";
import { initialDraft, policyKey, toPolicyRequest } from "./policy/policyDraft";
import AnnualResultsTable from "./results/AnnualResultsTable";
import RiskOverview from "./results/RiskOverview";
import WeatherProvenance from "./results/WeatherProvenance";
import { useBacktest } from "./useBacktest";

const BacktestCharts = lazy(() => import("./charts/BacktestCharts"));

interface Props {
  mode: PaletteMode;
  onToggleTheme: () => void;
}

export default function DashboardPage({ mode, onToggleTheme }: Props) {
  const [draft, setDraft] = useState(initialDraft);
  const { running, completed, notice, run, cancel } = useBacktest();
  const draftPolicy = toPolicyRequest(draft);
  const previous =
    completed &&
    (!draftPolicy || policyKey(draftPolicy) !== policyKey(completed.policy));
  const result = completed?.response;

  return (
    <>
      <Box
        component="header"
        sx={{
          position: "sticky",
          top: 0,
          zIndex: 4,
          bgcolor: "background.paper",
          borderBottom: 1,
          borderColor: "divider",
        }}
      >
        <Stack
          direction="row"
          alignItems="center"
          justifyContent="space-between"
          spacing={2}
          sx={{
            maxWidth: 1540,
            minHeight: 52,
            mx: "auto",
            px: { xs: 1.5, md: 3 },
          }}
        >
          <Typography component="h1" variant="h1">
            Weather Risk Lab
          </Typography>
          <Button onClick={onToggleTheme} color="inherit" size="small">
            {mode === "dark" ? "Light theme" : "Dark theme"}
          </Button>
        </Stack>
      </Box>
      <Box
        sx={{
          display: "grid",
          maxWidth: 1540,
          mx: "auto",
          p: { xs: 1.5, md: 2.5 },
          gridTemplateColumns: {
            xs: "minmax(0, 1fr)",
            lg: "280px minmax(0, 1fr)",
          },
          alignItems: "start",
          gap: 2,
        }}
      >
        <PolicyForm
          draft={draft}
          onDraftChange={setDraft}
          onRun={run}
          running={running}
          onCancel={cancel}
        />
        <Stack component="main" spacing={2} sx={{ minWidth: 0 }}>
          {notice && (
            <Alert severity={notice.severity}>
              {notice.message}
              {notice.details && notice.details.length > 0 && (
                <Box component="ul" sx={{ my: 0.5, pl: 2 }}>
                  {notice.details.map(({ field, code, message }) => (
                    <li key={JSON.stringify([field, code, message])}>
                      {field}: {message}
                    </li>
                  ))}
                </Box>
              )}
            </Alert>
          )}
          {running && (
            <Typography role="status" variant="body2" color="text.secondary">
              {"Retrieving weather history and running the backtest\u2026"}
            </Typography>
          )}
          {result ? (
            <>
              {previous && (
                <Alert severity="info">
                  Previous run{DETAIL_SEPARATOR}These results reflect the policy
                  shown below.
                </Alert>
              )}
              <Box>
                <Typography component="h2" variant="h2">
                  Risk overview
                </Typography>
                <Typography variant="body2" sx={{ mt: 0.5 }}>
                  {result.policy.location.name}
                  {DETAIL_SEPARATOR}
                  {formatDateRange(
                    result.policy.coverage_start,
                    result.policy.coverage_end,
                  )}
                </Typography>
                <Typography
                  variant="caption"
                  color="text.secondary"
                  component="p"
                >
                  Daily precipitation &gt; {result.policy.trigger.threshold} mm
                  {DETAIL_SEPARATOR}Binary payout{" "}
                  {formatGbp(result.policy.payout.amount)}
                  {DETAIL_SEPARATOR}
                  Annual limit{" "}
                  {formatGbp(result.policy.annual_coverage_limit.amount)}
                </Typography>
                <Typography
                  variant="caption"
                  color="text.secondary"
                  component="p"
                >
                  Historical results describe the observed period. Future
                  outcomes may differ.
                </Typography>
              </Box>
              <RiskOverview metrics={result.metrics} />
              <Suspense
                fallback={
                  <Typography role="status">
                    {"Loading charts\u2026"}
                  </Typography>
                }
              >
                <BacktestCharts result={result} />
              </Suspense>
              <AnnualResultsTable rows={result.annual_results} />
              <WeatherProvenance result={result} />
            </>
          ) : (
            <Paper variant="outlined" sx={{ p: { xs: 2, md: 3 } }}>
              <Typography component="h2" variant="h2">
                Risk overview
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Configure a policy and run a backtest to see annual payouts,
                risk metrics, and daily precipitation.
              </Typography>
            </Paper>
          )}
        </Stack>
      </Box>
    </>
  );
}
