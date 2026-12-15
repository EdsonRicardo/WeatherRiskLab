// @vitest-environment jsdom
import { StrictMode, act } from "react";
import { createRoot } from "react-dom/client";
import { ThemeProvider } from "@mui/material/styles";
import { expect, test, vi } from "vitest";

import Chart from "./Chart";
import { dashboardTheme } from "../../theme";

const engine = vi.hoisted(() => ({
  init: vi.fn(),
  use: vi.fn(),
  dispose: vi.fn(),
  resize: vi.fn(),
  setOption: vi.fn(),
  dispatchAction: vi.fn(),
}));

vi.mock("echarts/core", () => ({ init: engine.init, use: engine.use }));
vi.mock("echarts/charts", () => ({
  BarChart: {},
  LineChart: {},
  PieChart: {},
  ScatterChart: {},
}));
vi.mock("echarts/components", () => ({
  AriaComponent: {},
  DataZoomComponent: {},
  GridComponent: {},
  LegendComponent: {},
  MarkLineComponent: {},
  TooltipComponent: {},
}));
vi.mock("echarts/renderers", () => ({ CanvasRenderer: {} }));

test("StrictMode, theme changes and unmount clean up chart resources", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const observe = vi.fn();
  const disconnect = vi.fn();
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe = observe;
      disconnect = disconnect;
    },
  );
  engine.init.mockReturnValue(engine);
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  const option = { animation: false } as const;
  const dark = dashboardTheme("dark");
  const light = dashboardTheme("light");
  try {
    const render = (theme: typeof dark, subtitle: string) => (
      <StrictMode>
        <ThemeProvider theme={theme}>
          <Chart
            title="Daily precipitation"
            subtitle={subtitle}
            option={option}
            zoomable
          />
        </ThemeProvider>
      </StrictMode>
    );
    await act(async () => root.render(render(dark, "First")));
    const initializations = engine.init.mock.calls.length;
    const updates = engine.setOption.mock.calls.length;
    expect(initializations).toBe(2);
    expect(engine.dispose).toHaveBeenCalledTimes(1);
    await act(async () => root.render(render(dark, "Different subtitle")));
    expect(engine.init).toHaveBeenCalledTimes(initializations);
    expect(engine.setOption).toHaveBeenCalledTimes(updates);
    await act(async () => host.querySelector("button")?.click());
    expect(engine.dispatchAction).toHaveBeenCalledWith({
      type: "dataZoom",
      start: 0,
      end: 100,
    });
    await act(async () => root.render(render(light, "Light")));
    expect(engine.init).toHaveBeenCalledTimes(initializations + 1);
  } finally {
    await act(async () => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
  }
  expect(disconnect).toHaveBeenCalledTimes(observe.mock.calls.length);
  expect(engine.dispose).toHaveBeenCalledTimes(engine.init.mock.calls.length);
});
