import { useMemo, useState } from "react";
import Paper from "@mui/material/Paper";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import TableSortLabel from "@mui/material/TableSortLabel";
import Typography from "@mui/material/Typography";

import type { AnnualResult } from "../../api/contracts";
import { compareGbp, formatCount, formatGbp } from "../../formatting";

const columns = [
  { key: "year", label: "Year" },
  { key: "observed_days", label: "Observed days" },
  { key: "triggered_days", label: "Triggered days" },
  { key: "positive_payable_days", label: "Positive payable days" },
  { key: "gross_payout", label: "Gross payout" },
  { key: "actual_payout", label: "Actual payout" },
  { key: "annual_coverage_limit", label: "Annual limit" },
  { key: "coverage_exhausted", label: "Coverage status" },
] as const;

type SortKey = (typeof columns)[number]["key"];

export function compareAnnualResults(
  left: AnnualResult,
  right: AnnualResult,
  key: SortKey,
): number {
  const first = left[key];
  const second = right[key];
  if (typeof first === "object" && typeof second === "object") {
    return compareGbp(first.amount, second.amount);
  }
  if (typeof first === "number" && typeof second === "number")
    return first - second;
  return first === second ? 0 : first ? 1 : -1;
}

function cell(row: AnnualResult, key: SortKey): string {
  const value = row[key];
  if (typeof value === "object") return formatGbp(value.amount);
  if (typeof value === "boolean") return value ? "Exhausted" : "Available";
  return key === "year" ? String(value) : formatCount(value);
}

export default function AnnualResultsTable({
  rows,
}: {
  rows: readonly AnnualResult[];
}) {
  const [sort, setSort] = useState<{ key: SortKey; direction: "asc" | "desc" }>(
    {
      key: "year",
      direction: "asc",
    },
  );
  const sorted = useMemo(
    () =>
      [...rows].sort((a, b) => {
        const comparison = compareAnnualResults(a, b, sort.key);
        return (
          (sort.direction === "asc" ? comparison : -comparison) ||
          a.year - b.year
        );
      }),
    [rows, sort],
  );

  return (
    <Paper variant="outlined" sx={{ minWidth: 0 }}>
      <Typography component="h3" variant="subtitle1" sx={{ p: 1.75 }}>
        Annual results
      </Typography>
      <TableContainer
        role="region"
        aria-label="Scrollable annual results"
        tabIndex={0}
        sx={(theme) => ({
          maxHeight: 420,
          scrollbarColor:
            theme.palette.text.secondary + " " + theme.palette.background.paper,
          "&:focus-visible": {
            outline: "2px solid",
            outlineColor: "primary.main",
            outlineOffset: -2,
          },
          "@media (forced-colors: active)": { scrollbarColor: "auto" },
        })}
      >
        <Table size="small" stickyHeader aria-label="Annual backtest results">
          <TableHead>
            <TableRow>
              {columns.map(({ key, label }) => (
                <TableCell
                  key={key}
                  align={
                    key === "year" || key === "coverage_exhausted"
                      ? "left"
                      : "right"
                  }
                  sortDirection={sort.key === key ? sort.direction : false}
                  sx={{ whiteSpace: "nowrap" }}
                >
                  <TableSortLabel
                    active={sort.key === key}
                    direction={sort.key === key ? sort.direction : "asc"}
                    onClick={() =>
                      setSort({
                        key,
                        direction:
                          sort.key === key && sort.direction === "asc"
                            ? "desc"
                            : "asc",
                      })
                    }
                  >
                    {label}
                  </TableSortLabel>
                </TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {sorted.map((row) => (
              <TableRow key={row.year} hover>
                {columns.map(({ key }) => (
                  <TableCell
                    key={key}
                    component={key === "year" ? "th" : "td"}
                    scope={key === "year" ? "row" : undefined}
                    align={
                      key === "year" || key === "coverage_exhausted"
                        ? "left"
                        : "right"
                    }
                    sx={{
                      whiteSpace: "nowrap",
                      color:
                        key === "coverage_exhausted" && row.coverage_exhausted
                          ? "warning.main"
                          : undefined,
                    }}
                  >
                    {cell(row, key)}
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Paper>
  );
}
