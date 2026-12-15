import { afterEach, expect, test, vi } from "vitest";

import {
  describeError,
  runBacktest,
  searchLocations,
  validationFeedback,
} from "./client";
import { LONDON_REFERENCE_POLICY } from "./contracts";
import { SYNTHETIC_BACKTEST } from "../dashboard/fixtures.test-data";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("posts the exact policy with the optional projection once", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json(SYNTHETIC_BACKTEST));
  vi.stubGlobal("fetch", fetch);
  const result = await runBacktest(
    LONDON_REFERENCE_POLICY,
    new AbortController().signal,
  );
  expect(result).toEqual(SYNTHETIC_BACKTEST);
  expect(fetch).toHaveBeenCalledExactlyOnceWith(
    expect.stringMatching(
      /\/api\/v1\/backtests\?include_weather_history=true$/,
    ),
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify(LONDON_REFERENCE_POLICY),
    }),
  );
});

test("normalizes upstream and browser connection errors without retry", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json(
        {
          error: {
            code: "upstream_rate_limited",
            message: "Provider limited",
            details: [],
          },
        },
        { status: 503, headers: { "Retry-After": "10" } },
      ),
    )
    .mockRejectedValueOnce(new TypeError("failed to fetch"));
  vi.stubGlobal("fetch", fetch);
  const signal = new AbortController().signal;
  const limited = await runBacktest(LONDON_REFERENCE_POLICY, signal).catch(
    (error: unknown) => error,
  );
  expect(describeError(limited, "backtest")).toMatch(/rate limited.*10/);
  await expect(searchLocations("London", signal)).rejects.toMatchObject({
    kind: "network",
  });
  expect(fetch).toHaveBeenCalledTimes(2);
});

test.each([
  ["search", 15_000],
  ["backtest", 80_000],
] as const)(
  "enforces %s timeout separately from user cancellation",
  async (operation, timeout) => {
    vi.useFakeTimers();
    vi.stubGlobal(
      "fetch",
      (_: string, { signal }: RequestInit) =>
        new Promise((_resolve, reject) => {
          signal?.addEventListener("abort", () =>
            reject(new DOMException("aborted", "AbortError")),
          );
        }),
    );
    const controller = new AbortController();
    const ask = () =>
      operation === "search"
        ? searchLocations("London", controller.signal)
        : runBacktest(LONDON_REFERENCE_POLICY, controller.signal);
    const timedOut = expect(ask()).rejects.toMatchObject({ kind: "timeout" });
    await vi.advanceTimersByTimeAsync(timeout);
    await timedOut;
    const cancelled = expect(ask()).rejects.toMatchObject({
      kind: "cancelled",
    });
    controller.abort();
    await cancelled;
  },
);

test("preserves recognized validation messages and structured details", async () => {
  const message = "Local civil date 2011-12-30 was skipped.";
  const details = [
    {
      field: "body.coverage_start",
      code: "date",
      message: "Select another date.",
    },
  ];
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json(
          { error: { code: "invalid_weather_period", message, details } },
          { status: 422 },
        ),
      ),
  );
  const error: unknown = await runBacktest(
    LONDON_REFERENCE_POLICY,
    new AbortController().signal,
  ).catch((caught: unknown) => caught);
  expect(validationFeedback(error)).toEqual({ message, details });
  expect(describeError(error, "backtest")).toContain(message);
});

test.each([
  [422, "unknown"],
  [500, "validation_error"],
  [502, "upstream_invalid_data"],
  [502, "validation_error"],
])("uses a safe fallback for HTTP %i with code %s", async (status, code) => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      Response.json(
        {
          error: {
            code,
            message: "Synthetic private stack trace",
            details: [
              {
                field: "body",
                code: "debug",
                message: "Synthetic raw provider payload",
              },
            ],
          },
        },
        { status },
      ),
    ),
  );
  const caught: unknown = await runBacktest(
    LONDON_REFERENCE_POLICY,
    new AbortController().signal,
  ).catch((error: unknown) => error);
  expect(validationFeedback(caught)).toBeNull();
  expect(describeError(caught, "backtest")).not.toMatch(/private|raw provider/);
});

test("falls back safely for a malformed validation envelope", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      Response.json(
        {
          error: {
            code: "invalid_weather_period",
            message: {},
            details: [null, { field: "body" }],
          },
        },
        { status: 422 },
      ),
    ),
  );
  const error: unknown = await runBacktest(
    LONDON_REFERENCE_POLICY,
    new AbortController().signal,
  ).catch((caught: unknown) => caught);
  expect(validationFeedback(error)).toBeNull();
  expect(describeError(error, "backtest")).toBe(
    "The API rejected these parameters. Check the location and coverage period.",
  );
});
