import type {
  BarSeriesOption,
  LineSeriesOption,
  PieSeriesOption,
  ScatterSeriesOption,
} from "echarts/charts";
import type {
  AriaComponentOption,
  DataZoomComponentOption,
  GridComponentOption,
  LegendComponentOption,
  MarkLineComponentOption,
  TooltipComponentOption,
} from "echarts/components";
import type { ComposeOption } from "echarts/core";

import type { AnnualResult, DailyObservation } from "../../api/contracts";
import { coveragePercent, formatGbp, GBP_SYMBOL } from "../../formatting";

export type ChartOption = ComposeOption<
  | BarSeriesOption
  | LineSeriesOption
  | PieSeriesOption
  | ScatterSeriesOption
  | AriaComponentOption
  | DataZoomComponentOption
  | GridComponentOption
  | LegendComponentOption
  | MarkLineComponentOption
  | TooltipComponentOption
>;

export type ChartColors = {
  text: string;
  muted: string;
  grid: string;
  surface: string;
  actual: string;
  gross: string;
  threshold: string;
};

function appearance(colors: ChartColors): ChartOption {
  return {
    animation: false,
    aria: { enabled: true },
    textStyle: { color: colors.text, fontFamily: "system-ui, sans-serif" },
    grid: { left: 63, right: 24, top: 38, bottom: 34 },
    legend: { top: 0, left: 0, textStyle: { color: colors.muted } },
    tooltip: {
      trigger: "axis",
      renderMode: "richText",
      backgroundColor: colors.surface,
      borderColor: colors.grid,
      textStyle: { color: colors.text },
      confine: true,
    },
  };
}

function tooltipIndex(params: unknown): number {
  const first: unknown = Array.isArray(params) ? params[0] : params;
  return typeof first === "object" &&
    first !== null &&
    "dataIndex" in first &&
    typeof first.dataIndex === "number"
    ? first.dataIndex
    : -1;
}

function yearAxis(
  rows: readonly AnnualResult[],
  color: string,
): ChartOption["xAxis"] {
  return {
    type: "category",
    data: rows.map((row) => String(row.year)),
    axisLabel: { color },
  };
}

function compactPounds(value: number): string {
  return (
    GBP_SYMBOL +
    new Intl.NumberFormat("en-GB", {
      notation: "compact",
      maximumFractionDigits: 1,
    }).format(value)
  );
}

export function annualPayoutOption(
  rows: readonly AnnualResult[],
  colors: ChartColors,
): ChartOption {
  const base = appearance(colors);
  return {
    ...base,
    xAxis: yearAxis(rows, colors.muted),
    yAxis: {
      type: "value",
      axisLabel: { formatter: compactPounds, color: colors.muted },
      splitLine: { lineStyle: { color: colors.grid } },
    },
    tooltip: {
      ...base.tooltip,
      formatter: (params: unknown) => {
        const row = rows[tooltipIndex(params)];
        return row
          ? [
              String(row.year),
              "Gross: " + formatGbp(row.gross_payout.amount),
              "Actual: " + formatGbp(row.actual_payout.amount),
              "Annual limit: " + formatGbp(row.annual_coverage_limit.amount),
            ].join("\n")
          : "";
      },
    },
    series: [
      {
        type: "bar",
        name: "Gross",
        data: rows.map((row) => Number(row.gross_payout.amount)),
        itemStyle: { color: colors.gross },
        barMaxWidth: 22,
      },
      {
        type: "bar",
        name: "Actual",
        data: rows.map((row) => Number(row.actual_payout.amount)),
        itemStyle: { color: colors.actual },
        barMaxWidth: 22,
      },
      {
        type: "line",
        name: "Annual limit",
        data: rows.map((row) => Number(row.annual_coverage_limit.amount)),
        showSymbol: false,
        lineStyle: { color: colors.threshold, type: "dashed" },
        itemStyle: { color: colors.threshold },
      },
    ],
  };
}

export function eventDaysOption(
  rows: readonly AnnualResult[],
  colors: ChartColors,
): ChartOption {
  const base = appearance(colors);
  return {
    ...base,
    xAxis: yearAxis(rows, colors.muted),
    yAxis: {
      type: "value",
      minInterval: 1,
      axisLabel: { color: colors.muted },
      splitLine: { lineStyle: { color: colors.grid } },
    },
    series: [
      {
        type: "bar",
        name: "Triggered days",
        data: rows.map((row) => row.triggered_days),
        itemStyle: { color: colors.gross },
        barMaxWidth: 18,
      },
      {
        type: "bar",
        name: "Positive payable days",
        data: rows.map((row) => row.positive_payable_days),
        itemStyle: { color: colors.actual },
        barMaxWidth: 18,
      },
    ],
  };
}

export function triggerYearCounts(rows: readonly AnnualResult[]) {
  const triggered = rows.filter((row) => row.triggered_days > 0).length;
  return { triggered, untriggered: rows.length - triggered };
}

export function probabilityOption(
  counts: ReturnType<typeof triggerYearCounts>,
  colors: ChartColors,
): ChartOption {
  const base = appearance(colors);
  return {
    animation: false,
    tooltip: { ...base.tooltip, trigger: "item", formatter: "{b}: {c}" },
    series: [
      {
        type: "pie",
        radius: ["70%", "92%"],
        stillShowZeroSum: false,
        label: { show: false },
        emphasis: { scale: false },
        data: [
          {
            name: "Years with a trigger",
            value: counts.triggered,
            itemStyle: { color: colors.actual },
          },
          {
            name: "Years without a trigger",
            value: counts.untriggered,
            itemStyle: { color: colors.gross },
          },
        ],
      },
    ],
  };
}

export function utilizationOption(
  rows: readonly AnnualResult[],
  colors: ChartColors,
): ChartOption {
  const base = appearance(colors);
  const utilization = rows.map((row) =>
    coveragePercent(row.actual_payout.amount, row.annual_coverage_limit.amount),
  );
  return {
    ...base,
    grid: { left: 55, right: 24, top: 18, bottom: 34 },
    xAxis: yearAxis(rows, colors.muted),
    yAxis: {
      type: "value",
      min: 0,
      max: 100,
      axisLabel: { formatter: "{value}%", color: colors.muted },
      splitLine: { lineStyle: { color: colors.grid } },
    },
    tooltip: {
      ...base.tooltip,
      formatter: (params: unknown) => {
        const index = tooltipIndex(params);
        const row = rows[index];
        return row
          ? [
              String(row.year),
              "Utilization: " + String(utilization[index]) + "%",
              "Paid: " + formatGbp(row.actual_payout.amount),
              "Limit: " + formatGbp(row.annual_coverage_limit.amount),
            ].join("\n")
          : "";
      },
    },
    series: [
      {
        type: "bar",
        data: utilization,
        barMaxWidth: 24,
        itemStyle: { color: colors.actual },
      },
    ],
  };
}

export function precipitationOption(
  observations: readonly DailyObservation[],
  threshold: number,
  colors: ChartColors,
): ChartOption {
  const base = appearance(colors);
  const byDate = new Map(
    observations.map((point) => [point.date, point.value]),
  );
  const exceedances = observations.filter((point) => point.value > threshold);
  return {
    ...base,
    grid: { left: 54, right: 24, top: 38, bottom: 74 },
    xAxis: {
      type: "category",
      data: observations.map((point) => point.date),
      boundaryGap: false,
      axisLabel: { color: colors.muted, hideOverlap: true },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: ({ max }: { max: number }) => Math.max(1, max, threshold),
      axisLabel: { formatter: "{value}", color: colors.muted },
      splitLine: { lineStyle: { color: colors.grid } },
    },
    dataZoom: [
      {
        type: "inside",
        xAxisIndex: 0,
        zoomOnMouseWheel: true,
        moveOnMouseMove: true,
      },
      {
        type: "slider",
        xAxisIndex: 0,
        bottom: 12,
        height: 24,
        textStyle: { color: colors.muted },
      },
    ],
    tooltip: {
      ...base.tooltip,
      formatter: (params: unknown) => {
        const first: unknown = Array.isArray(params) ? params[0] : params;
        if (
          typeof first !== "object" ||
          first === null ||
          !("axisValue" in first) ||
          typeof first.axisValue !== "string"
        )
          return "";
        const value = byDate.get(first.axisValue);
        return value === undefined
          ? ""
          : first.axisValue +
              "\nPrecipitation: " +
              value +
              " mm" +
              (value > threshold ? "\nAbove policy threshold" : "");
      },
    },
    series: [
      {
        type: "line",
        name: "Precipitation",
        data: observations.map((point) => point.value),
        showSymbol: false,
        lineStyle: { width: 1, color: colors.actual },
        itemStyle: { color: colors.actual },
        markLine: {
          symbol: "none",
          label: {
            formatter: String(threshold) + " mm",
            color: colors.threshold,
            position: "insideEndTop",
          },
          lineStyle: { color: colors.threshold, type: "dashed" },
          data: [{ yAxis: threshold }],
        },
      },
      {
        type: "scatter",
        name: "Above threshold",
        data: exceedances.map((point) => [point.date, point.value]),
        symbolSize: 5,
        itemStyle: { color: colors.threshold },
      },
    ],
  };
}
