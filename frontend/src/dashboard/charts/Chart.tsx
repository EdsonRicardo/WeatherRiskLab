import { useEffect, useRef, type ReactNode } from "react";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";
import { BarChart, LineChart, PieChart, ScatterChart } from "echarts/charts";
import {
  AriaComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from "echarts/components";
import { init, use, type EChartsType } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";

import type { ChartOption } from "./chartOptions";

use([
  BarChart,
  LineChart,
  PieChart,
  ScatterChart,
  AriaComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  CanvasRenderer,
]);

interface Props {
  title: string;
  subtitle?: string;
  option: ChartOption;
  height?: number;
  zoomable?: boolean;
  centerLabel?: string;
  children?: ReactNode;
}

export default function Chart({
  title,
  subtitle,
  option,
  height = 238,
  zoomable,
  centerLabel,
  children,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const chart = useRef<EChartsType | null>(null);
  const mode = useTheme().palette.mode;

  useEffect(() => {
    const node = container.current;
    if (!node) return;
    const instance = init(node, mode === "dark" ? "dark" : undefined, {
      renderer: "canvas",
    });
    chart.current = instance;
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(node);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, [mode]);

  useEffect(() => {
    chart.current?.setOption(
      { ...option, backgroundColor: "transparent" },
      { notMerge: true },
    );
  }, [mode, option]);

  return (
    <Paper variant="outlined" sx={{ minWidth: 0, p: 1.75 }}>
      <Stack
        direction="row"
        justifyContent="space-between"
        alignItems="flex-start"
        spacing={1}
      >
        <Box>
          <Typography component="h3" variant="subtitle1">
            {title}
          </Typography>
          {subtitle && (
            <Typography variant="caption" color="text.secondary">
              {subtitle}
            </Typography>
          )}
        </Box>
        {zoomable && (
          <Button
            size="small"
            onClick={() =>
              chart.current?.dispatchAction({
                type: "dataZoom",
                start: 0,
                end: 100,
              })
            }
          >
            Reset zoom
          </Button>
        )}
      </Stack>
      <Box sx={{ position: "relative", mt: 1 }}>
        <Box
          ref={container}
          role="img"
          aria-label={centerLabel ? title + ": " + centerLabel : title}
          sx={{ width: "100%", height }}
        />
        {centerLabel && (
          <Typography
            aria-hidden="true"
            sx={{
              position: "absolute",
              inset: 0,
              display: "grid",
              placeItems: "center",
              pointerEvents: "none",
              fontSize: "1.5rem",
              fontWeight: 700,
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {centerLabel}
          </Typography>
        )}
      </Box>
      {children}
    </Paper>
  );
}
