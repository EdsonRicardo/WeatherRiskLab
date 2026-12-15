import { afterEach, expect, test, vi } from "vitest";

import { describeError, runBacktest, searchLocations } from "./client";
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
