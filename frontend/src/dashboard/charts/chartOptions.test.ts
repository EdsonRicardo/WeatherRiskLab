import { expect, test } from "vitest";

import { SYNTHETIC_BACKTEST } from "../fixtures.test-data";
import {
  annualPayoutOption,
  precipitationOption,
  probabilityOption,
  triggerYearCounts,
} from "./chartOptions";

const colors = {
  text: "#fff",
  muted: "#ccc",
  grid: "#345",
  surface: "#123",
  actual: "#0a8",
  gross: "#078",
  threshold: "#a60",
};

test("daily chart preserves dates and extremes and highlights strictly above the threshold", () => {
  const observations = SYNTHETIC_BACKTEST.weather_history?.observations ?? [];
  const option = precipitationOption(observations, 20, colors);
  expect(option.xAxis).toMatchObject({
    data: ["2000-01-01", "2000-01-02", "2000-01-03"],
  });
  expect(option.series).toMatchObject([
    {
      type: "line",
      data: [20, 20.01, 182.3],
      showSymbol: false,
      markLine: { data: [{ yAxis: 20 }] },
    },
    {
      type: "scatter",
      data: [
        ["2000-01-02", 20.01],
        ["2000-01-03", 182.3],
      ],
    },
  ]);
  expect(option.dataZoom).toMatchObject([
    { type: "inside", zoomOnMouseWheel: true },
    { type: "slider" },
  ]);
});

test("annual payout charts keep exact tooltip amounts separate from numeric coordinates", () => {
  const option = annualPayoutOption(SYNTHETIC_BACKTEST.annual_results, colors);
  const tooltip = option.tooltip as { formatter: (params: unknown) => string };
  const axis = option.yAxis as {
    axisLabel: { formatter: (value: number) => string };
  };
  expect(axis.axisLabel.formatter(10000)).toBe("\u00a310k");
  expect(tooltip.formatter([{ dataIndex: 0 }])).toContain(
    "Actual: \u00a310,000.01",
  );
  expect(option.series).toMatchObject([
    {},
    { data: [10000.01, 100000] },
    { name: "Annual limit" },
  ]);
});

test.each([
  [0, 0, 0, 2],
  [365, 0, 1, 1],
  [365, 1, 2, 0],
])(
  "probability doughnut counts each year with trigger days (%i, %i)",
  (first, second, triggered, untriggered) => {
    const rows = SYNTHETIC_BACKTEST.annual_results.map((row, index) => ({
      ...row,
      triggered_days: index === 0 ? first : second,
      positive_payable_days: 0,
    }));
    const counts = triggerYearCounts(rows);
    expect(counts).toEqual({ triggered, untriggered });
    expect(probabilityOption(counts, colors).series).toMatchObject([
      {
        type: "pie",
        radius: ["70%", "92%"],
        stillShowZeroSum: false,
        data: [{ value: triggered }, { value: untriggered }],
      },
    ]);
  },
);
