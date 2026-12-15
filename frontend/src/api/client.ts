import type {
  ApiErrorDetail,
  BacktestResponse,
  LocationMatch,
  PolicyRequest,
} from "./contracts";

const API_BASE_URL = (
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ||
  "http://127.0.0.1:8000"
).replace(/\/+$/, "");

type FailureKind =
  "cancelled" | "timeout" | "network" | "http" | "invalid_response";

export class ApiError extends Error {
  constructor(
    readonly kind: FailureKind,
    readonly code?: string,
    readonly status?: number,
    readonly retryAfter?: string,
    readonly details: readonly ApiErrorDetail[] = [],
    readonly publicMessage?: string,
  ) {
    super(code ?? kind);
    this.name = "ApiError";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isDate(value: unknown): value is string {
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);
}

function isDecimal(value: unknown): value is string {
  return typeof value === "string" && /^\d+(?:\.\d+)?$/.test(value);
}

function isMoney(value: unknown): boolean {
  return isRecord(value) && value.currency === "GBP" && isDecimal(value.amount);
}

function isLocation(value: unknown): boolean {
  return (
    isRecord(value) &&
    typeof value.name === "string" &&
    isNumber(value.latitude) &&
    isNumber(value.longitude) &&
    typeof value.timezone === "string"
  );
}

function isBacktest(value: unknown): value is BacktestResponse {
  if (!isRecord(value)) return false;
  const {
    policy,
    annual_results: annual,
    metrics,
    provenance,
    weather_history: history,
  } = value;
  if (
    !isRecord(policy) ||
    !isLocation(policy.location) ||
    !isRecord(policy.trigger) ||
    !isDate(policy.coverage_start) ||
    !isDate(policy.coverage_end) ||
    !isNumber(policy.trigger.threshold) ||
    policy.trigger.unit !== "mm" ||
    !isMoney(policy.payout) ||
    !isMoney(policy.annual_coverage_limit) ||
    !Array.isArray(annual) ||
    !isRecord(metrics) ||
    !isRecord(provenance)
  )
    return false;

  return (
    annual.every(
      (row) =>
        isRecord(row) &&
        [
          "year",
          "observed_days",
          "triggered_days",
          "positive_payable_days",
        ].every((key) => isNumber(row[key])) &&
        ["gross_payout", "actual_payout", "annual_coverage_limit"].every(
          (key) => isMoney(row[key]),
        ) &&
        typeof row.coverage_exhausted === "boolean",
    ) &&
    [
      "total_gross_payout",
      "total_actual_payout",
      "expected_annual_loss",
      "maximum_annual_payout",
    ].every((key) => isMoney(metrics[key])) &&
    [
      "historical_burn_rate",
      "annual_trigger_probability",
      "annual_coverage_exhaustion_frequency",
    ].every((key) => isDecimal(metrics[key])) &&
    [
      "years_analyzed",
      "total_observations",
      "total_triggered_days",
      "total_positive_payable_days",
      "years_with_exhausted_coverage",
    ].every((key) => isNumber(metrics[key])) &&
    (metrics.empirical_return_period === null ||
      isDecimal(metrics.empirical_return_period)) &&
    typeof provenance.aggregation_method === "string" &&
    isNumber(provenance.hourly_observation_count) &&
    Array.isArray(provenance.sources) &&
    provenance.sources.every(
      (source) =>
        isRecord(source) &&
        typeof source.provider === "string" &&
        typeof source.requested_model === "string" &&
        isNumber(source.grid_latitude) &&
        isNumber(source.grid_longitude) &&
        typeof source.retrieved_at === "string" &&
        isDate(source.utc_start_date) &&
        isDate(source.utc_end_date),
    ) &&
    (history === undefined ||
      (isRecord(history) &&
        history.unit === "mm" &&
        Array.isArray(history.observations) &&
        history.observations.every(
          (point) =>
            isRecord(point) &&
            isDate(point.date) &&
            isNumber(point.value) &&
            point.value >= 0,
        )))
  );
}

function isSearch(value: unknown): value is { results: LocationMatch[] } {
  return (
    isRecord(value) &&
    Array.isArray(value.results) &&
    value.results.every(
      (item) =>
        isRecord(item) &&
        isLocation(item.location) &&
        isNumber(item.provider_location_id),
    )
  );
}

async function request(
  path: string,
  timeoutMs: number,
  signal: AbortSignal,
  init: RequestInit = {},
): Promise<unknown> {
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  signal.addEventListener("abort", cancel, { once: true });
  if (signal.aborted) cancel();
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetch(API_BASE_URL + "/api/v1" + path, {
      ...init,
      signal: controller.signal,
    });
    if (!response.ok) {
      const payload: unknown = await response.json().catch(() => null);
      const error =
        isRecord(payload) && isRecord(payload.error) ? payload.error : null;
      const details = Array.isArray(error?.details)
        ? error.details.filter(
            (entry): entry is ApiErrorDetail =>
              isRecord(entry) &&
              typeof entry.field === "string" &&
              typeof entry.code === "string" &&
              typeof entry.message === "string",
          )
        : [];
      throw new ApiError(
        "http",
        typeof error?.code === "string" ? error.code : undefined,
        response.status,
        response.headers.get("Retry-After") ?? undefined,
        details,
        typeof error?.message === "string" ? error.message : undefined,
      );
    }
    try {
      return await response.json();
    } catch (error) {
      if (controller.signal.aborted || !(error instanceof SyntaxError))
        throw error;
      throw new ApiError("invalid_response");
    }
  } catch (error) {
    if (signal.aborted) throw new ApiError("cancelled");
    if (timedOut) throw new ApiError("timeout");
    if (error instanceof ApiError) throw error;
    throw new ApiError("network");
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", cancel);
  }
}

export async function searchLocations(
  term: string,
  signal: AbortSignal,
): Promise<LocationMatch[]> {
  const params = new URLSearchParams({ q: term, limit: "10" });
  const payload = await request(
    "/locations/search?" + params.toString(),
    15_000,
    signal,
  );
  if (!isSearch(payload)) throw new ApiError("invalid_response");
  return payload.results;
}

export async function runBacktest(
  policy: PolicyRequest,
  signal: AbortSignal,
): Promise<BacktestResponse> {
  const payload = await request(
    "/backtests?include_weather_history=true",
    80_000,
    signal,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(policy),
    },
  );
  if (!isBacktest(payload)) throw new ApiError("invalid_response");
  return payload;
}

const validationCodes: Readonly<Partial<Record<number, readonly string[]>>> = {
  400: ["malformed_json", "ambiguous_query"],
  413: ["body_too_large"],
  422: [
    "validation_error",
    "unsupported_parameter",
    "invalid_period",
    "invalid_backtest_period",
    "period_too_long",
    "invalid_timezone",
    "invalid_weather_period",
  ],
};

export function validationFeedback(error: unknown) {
  if (
    !(error instanceof ApiError) ||
    error.kind !== "http" ||
    error.status === undefined ||
    error.code === undefined ||
    !validationCodes[error.status]?.includes(error.code)
  ) {
    return null;
  }
  const message = error.publicMessage?.trim();
  if (!message && !error.details.length) return null;
  return {
    message: message || "Check the request details below.",
    details: error.details,
  };
}

export function describeError(
  error: unknown,
  operation: "backtest" | "search",
): string {
  if (!(error instanceof ApiError)) return "An unexpected error occurred.";
  if (error.kind === "cancelled") return "Request cancelled.";
  if (error.kind === "timeout" || error.status === 504) {
    return operation === "backtest"
      ? "The backtest timed out. Try again or shorten the coverage period."
      : "Location search timed out. Try again.";
  }
  if (error.kind === "network")
    return "The Weather Risk Lab API is unreachable.";
  if (error.kind === "invalid_response")
    return "The API returned an unexpected response.";
  if (error.code === "upstream_rate_limited") {
    return (
      "The data provider is rate limited. Try again later." +
      (error.retryAfter ? " Retry-After: " + error.retryAfter + "." : "")
    );
  }
  if (error.code === "service_busy")
    return "The service is busy. Try again shortly.";
  if (error.code === "upstream_invalid_data") {
    return "The data provider returned incomplete or invalid data.";
  }
  if (error.status === 502)
    return "The data provider could not complete the request. Try again later.";
  const validation = validationFeedback(error);
  if (validation) {
    return [
      validation.message,
      ...validation.details.map(({ field, message }) => field + ": " + message),
    ].join(" ");
  }
  if (error.status === 422) {
    return "The API rejected these parameters. Check the location and coverage period.";
  }
  return "The API could not complete the request.";
}
