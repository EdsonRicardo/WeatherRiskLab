// @vitest-environment jsdom
import { act, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import App from "../App";
import { LONDON_REFERENCE_POLICY, type LocationMatch } from "../api/contracts";
import { SYNTHETIC_BACKTEST } from "./fixtures.test-data";

vi.mock("./charts/Chart", () => ({
  default: ({
    title,
    centerLabel,
    children,
  }: {
    title: string;
    centerLabel?: string;
    children?: ReactNode;
  }) => (
    <>
      <div
        role="img"
        aria-label={centerLabel ? title + ": " + centerLabel : title}
      />
      {children}
    </>
  ),
}));

let root: Root;
let host: HTMLDivElement;
let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  fetchMock = vi.fn<typeof fetch>();
  vi.stubGlobal("fetch", fetchMock);
  window.localStorage.clear();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});

afterEach(async () => {
  await act(async () => root.unmount());
  host.remove();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function deferred() {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

function button(name: string): HTMLButtonElement {
  const item = [...document.querySelectorAll("button")].find(
    (element) => element.textContent?.trim() === name,
  );
  if (!item) throw new Error("Missing button: " + name);
  return item;
}

function input(label: string): HTMLInputElement {
  const labelElement = [...host.querySelectorAll("label")].find(
    (element) => element.textContent?.trim() === label,
  );
  const element = labelElement && document.getElementById(labelElement.htmlFor);
  if (!(element instanceof HTMLInputElement))
    throw new Error("Missing input: " + label);
  return element;
}

async function mount() {
  await act(async () => root.render(<App />));
}

async function click(name: string) {
  await act(async () => button(name).click());
}

async function type(label: string, value: string) {
  await act(async () => {
    const element = input(label);
    element.focus();
    const setter = Object.getOwnPropertyDescriptor(
      HTMLInputElement.prototype,
      "value",
    )?.set;
    setter?.call(element, value);
    element.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function match(name: string, id: number): LocationMatch {
  return {
    location: {
      name,
      latitude: 51,
      longitude: -0.1,
      timezone: "Europe/London",
    },
    provider_location_id: id,
    country: "United Kingdom",
    country_code: "GB",
    admin1: "England",
    admin2: null,
    admin3: null,
    admin4: null,
  };
}

async function pickLocation(name: string) {
  const option = [
    ...document.querySelectorAll<HTMLElement>('[role="option"]'),
  ].find((element) => element.textContent?.includes(name));
  if (!option) throw new Error("Missing option: " + name);
  await act(async () => option.click());
}

test("initial dashboard and exact London preset make no requests until Run", async () => {
  await mount();
  expect(host.textContent).toContain("Configure a policy");
  expect(fetchMock).not.toHaveBeenCalled();
  await click("Load London preset");
  const locationInput = input("Location");
  expect(locationInput.value).toBe("London, United Kingdom");
  const locationDescription = locationInput.getAttribute("aria-describedby");
  expect(document.getElementById(locationDescription ?? "")?.textContent).toBe(
    "London, United Kingdom \u00b7 Europe/London",
  );
  expect(host.textContent).toContain("Daily precipitation \u00b7 Greater than");
  expect(input("Binary payout (GBP)").value).toBe("10000.00");
  expect(fetchMock).not.toHaveBeenCalled();

  const pending = deferred();
  fetchMock.mockReturnValue(pending.promise);
  await act(async () => {
    const run = button("Run backtest");
    run.click();
    run.click();
  });
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual(
    LONDON_REFERENCE_POLICY,
  );
  expect(button("Running backtest\u2026").disabled).toBe(true);
  await act(async () => pending.resolve(Response.json(SYNTHETIC_BACKTEST)));
  await act(async () => vi.dynamicImportSettled());
  expect(host.textContent).toContain("\u00a355,000.005");
  expect(host.textContent).toContain("\u00a33,000,000.00");
  expect(host.textContent).toContain("Weather provenance");
  expect(host.textContent).toContain("Not confirmed");
  expect(host.textContent).toContain(
    "London, United Kingdom \u00b7 2000-01-01 \u2013 2024-12-31",
  );
  expect(host.textContent).toContain(
    "20 mm \u00b7 Binary payout \u00a310,000.00 \u00b7 Annual limit \u00a3100,000.00",
  );
  expect(host.textContent).toContain("The provider\u2019s weather grid");
  expect(host.textContent).toContain("2000-01-01 \u2013 2001-12-31: ");
  expect(host.textContent).toContain("Mean yearly payout");
  expect(
    host
      .querySelector('[aria-label="Scrollable annual results"]')
      ?.getAttribute("tabindex"),
  ).toBe("0");
  expect(
    host.querySelector('[aria-label="Annual trigger probability: 100%"]'),
  ).not.toBeNull();
  expect(
    [...host.querySelectorAll("li")].map((item) => item.textContent),
  ).toEqual(
    expect.arrayContaining([
      "Years with a trigger2",
      "Years without a trigger0",
    ]),
  );
  expect(
    host.querySelector('[aria-label="Daily precipitation"]'),
  ).not.toBeNull();
});

test("debounced location results reject stale responses and typing clears the selected location", async () => {
  vi.useFakeTimers();
  const slow = deferred();
  const fast = deferred();
  fetchMock.mockReturnValueOnce(slow.promise).mockReturnValueOnce(fast.promise);
  await mount();
  await type("Location", "Ber");
  await act(async () => vi.advanceTimersByTimeAsync(299));
  expect(fetchMock).not.toHaveBeenCalled();
  await act(async () => vi.advanceTimersByTimeAsync(1));
  expect(fetchMock.mock.calls[0][0]).toMatch(/q=Ber/);
  await type("Location", "Bri");
  expect(fetchMock.mock.calls[0][1]?.signal?.aborted).toBe(true);
  await act(async () => vi.advanceTimersByTimeAsync(300));
  expect(fetchMock.mock.calls[1][0]).toMatch(/q=Bri/);
  await act(async () =>
    fast.resolve(Response.json({ results: [match("Bristol", 1)] })),
  );
  await act(async () =>
    slow.resolve(Response.json({ results: [match("Berlin", 2)] })),
  );
  expect(document.body.textContent).toContain("Bristol");
  expect(document.body.textContent).not.toContain("Berlin");
  await pickLocation("Bristol");
  expect(input("Location").value).toBe("Bristol");
  await act(async () => vi.advanceTimersByTimeAsync(300));
  expect(fetchMock).toHaveBeenCalledTimes(2);
  await type("Location", "Bath");
  await click("Run backtest");
  expect(host.textContent).toContain("Select a location.");
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

test("clear control removes the preset location from the policy", async () => {
  await mount();
  await click("Load London preset");
  const clear = host.querySelector<HTMLButtonElement>('button[title="Clear"]');
  expect(clear).not.toBeNull();
  await act(async () => clear?.click());
  expect(input("Location").value).toBe("");
  await click("Run backtest");
  expect(host.textContent).toContain("Select a location.");
  expect(fetchMock).not.toHaveBeenCalled();
});

test("preserves a previous result when an edited policy fails", async () => {
  const { weather_history: unused, ...withoutWeather } = SYNTHETIC_BACKTEST;
  expect(unused).toBeDefined();
  fetchMock
    .mockResolvedValueOnce(Response.json(withoutWeather))
    .mockResolvedValueOnce(
      Response.json(
        {
          error: {
            code: "upstream_invalid_data",
            message: "Incomplete",
            details: [],
          },
        },
        { status: 502 },
      ),
    );
  await mount();
  await click("Load London preset");
  await click("Run backtest");
  await act(async () => vi.dynamicImportSettled());
  expect(host.textContent).toContain("Daily precipitation is unavailable");
  expect(fetchMock).toHaveBeenCalledTimes(1);
  await type("Daily threshold (mm)", "25");
  expect(host.textContent).toContain("Previous run \u00b7 These results");
  await click("Run backtest");
  expect(host.textContent).toContain("incomplete or invalid data");
  expect(host.textContent).toContain("\u00a355,000.005");
  expect(host.textContent).toContain("Daily precipitation > 20 mm");
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

test("cancelled backtests cannot supersede newer successful results", async () => {
  const earlier = deferred();
  const later = deferred();
  fetchMock
    .mockReturnValueOnce(earlier.promise)
    .mockReturnValueOnce(later.promise);
  await mount();
  await click("Load London preset");
  await click("Run backtest");
  await click("Cancel");
  expect(fetchMock.mock.calls[0][1]?.signal?.aborted).toBe(true);
  expect(host.textContent).toContain("server may still finish");
  await click("Run backtest");
  await act(async () => later.resolve(Response.json(SYNTHETIC_BACKTEST)));
  await act(async () =>
    earlier.resolve(
      Response.json({
        ...SYNTHETIC_BACKTEST,
        metrics: {
          ...SYNTHETIC_BACKTEST.metrics,
          expected_annual_loss: { amount: "1.91", currency: "GBP" },
        },
      }),
    ),
  );
  expect(host.textContent).toContain("\u00a355,000.005");
  expect(host.textContent).not.toContain("\u00a31.91");
});

test("nullable return period and theme preference are represented", async () => {
  fetchMock.mockResolvedValue(
    Response.json({
      ...SYNTHETIC_BACKTEST,
      metrics: { ...SYNTHETIC_BACKTEST.metrics, empirical_return_period: null },
    }),
  );
  await mount();
  expect(button("Light theme")).toBeTruthy();
  await click("Light theme");
  expect(button("Dark theme")).toBeTruthy();
  expect(window.localStorage.getItem("weather-risk-lab:color-mode")).toBe(
    "light",
  );
  await click("Load London preset");
  await click("Run backtest");
  expect(host.querySelector('[title="No triggered years"]')?.textContent).toBe(
    "\u2014",
  );
});

test("probability uses the backend percentage while the doughnut counts observed annual results", async () => {
  fetchMock.mockResolvedValue(
    Response.json({
      ...SYNTHETIC_BACKTEST,
      annual_results: SYNTHETIC_BACKTEST.annual_results.map((row) => ({
        ...row,
        triggered_days: 0,
        positive_payable_days: 0,
      })),
      // Distinct test sentinel to verify where the percentage is read.
      metrics: {
        ...SYNTHETIC_BACKTEST.metrics,
        annual_trigger_probability: "0.123456789",
      },
    }),
  );
  await mount();
  await click("Load London preset");
  await click("Run backtest");
  await act(async () => vi.dynamicImportSettled());
  expect(
    host.querySelector('[aria-label="Annual trigger probability: 12.35%"]'),
  ).not.toBeNull();
  expect(
    [...host.querySelectorAll("li")].map((item) => item.textContent),
  ).toEqual(
    expect.arrayContaining([
      "Years with a trigger0",
      "Years without a trigger2",
    ]),
  );
});

test("renders the backend validation message and field details as plain text", async () => {
  const message =
    "Local civil date 2011-12-30 was skipped. <strong>Choose another period.</strong>";
  fetchMock.mockResolvedValue(
    Response.json(
      {
        error: {
          code: "invalid_weather_period",
          message,
          details: [
            {
              field: "body.coverage_start",
              code: "date",
              message: "Select another start date.",
            },
            {
              field: "body.coverage_end",
              code: "date",
              message: "Select another end date.",
            },
          ],
        },
      },
      { status: 422 },
    ),
  );
  await mount();
  await click("Load London preset");
  await click("Run backtest");
  const alert = host.querySelector('[role="alert"]');
  expect(alert?.textContent).toContain(message);
  expect(alert?.querySelector("strong")).toBeNull();
  expect(
    [...alert!.querySelectorAll("li")].map((item) => item.textContent),
  ).toEqual([
    "body.coverage_start: Select another start date.",
    "body.coverage_end: Select another end date.",
  ]);
});
