import {
  LONDON_REFERENCE_POLICY,
  type Location,
  type PolicyRequest,
} from "../../api/contracts";

export type PolicyDraft = {
  location: Location | null;
  startYear: string;
  endYear: string;
  threshold: string;
  payout: string;
  annualLimit: string;
};

export type DraftErrors = Partial<Record<keyof PolicyDraft, string>>;

export function draftFromPolicy(policy: PolicyRequest): PolicyDraft {
  return {
    location: policy.location,
    startYear: policy.coverage_start.slice(0, 4),
    endYear: policy.coverage_end.slice(0, 4),
    threshold: String(policy.trigger.threshold),
    payout: policy.payout.amount,
    annualLimit: policy.annual_coverage_limit.amount,
  };
}

export function initialDraft(): PolicyDraft {
  return {
    ...draftFromPolicy(LONDON_REFERENCE_POLICY),
    location: null,
  };
}

function validAmount(value: string): boolean {
  if (value !== value.trim() || !/^(0|[1-9]\d{0,9})(\.\d{1,2})?$/.test(value))
    return false;
  const [whole, fraction = ""] = value.split(".");
  const pence = BigInt(whole + fraction.padEnd(2, "0"));
  return pence >= 1n && pence <= 100_000_000_000n;
}

export function validateDraft(
  draft: PolicyDraft,
  now = new Date(),
): DraftErrors {
  const errors: DraftErrors = {};
  if (!draft.location) errors.location = "Select a location.";
  if (!/^\d{4}$/.test(draft.startYear) || Number(draft.startYear) < 1940) {
    errors.startYear = "Enter a year from 1940 onward.";
  }
  if (!/^\d{4}$/.test(draft.endYear)) {
    errors.endYear = "Enter a four-digit year.";
  } else if (
    !errors.startYear &&
    Number(draft.endYear) < Number(draft.startYear)
  ) {
    errors.endYear = "End year must be on or after start year.";
  } else if (
    !errors.startYear &&
    Number(draft.endYear) - Number(draft.startYear) >= 25
  ) {
    errors.endYear = "Select at most 25 complete calendar years.";
  } else if (draft.location) {
    try {
      const localYear = new Intl.DateTimeFormat("en-GB", {
        year: "numeric",
        timeZone: draft.location.timezone,
      }).format(now);
      if (Number(draft.endYear) >= Number(localYear)) {
        errors.endYear = "End year must be a completed calendar year.";
      }
    } catch {
      errors.location = "The selected location has an unsupported timezone.";
    }
  }
  if (
    !/^(?:\d+\.?\d*|\.\d+)$/.test(draft.threshold) ||
    !Number.isFinite(Number(draft.threshold))
  ) {
    errors.threshold = "Enter a finite nonnegative value in mm.";
  }
  if (!validAmount(draft.payout))
    errors.payout = "Enter \u00a30.01 to \u00a31,000,000,000.00.";
  if (!validAmount(draft.annualLimit))
    errors.annualLimit = "Enter \u00a30.01 to \u00a31,000,000,000.00.";
  return errors;
}

export function toPolicyRequest(draft: PolicyDraft): PolicyRequest | null {
  if (!draft.location || Object.keys(validateDraft(draft)).length > 0)
    return null;
  return {
    location: { ...draft.location },
    coverage_start: draft.startYear + "-01-01",
    coverage_end: draft.endYear + "-12-31",
    trigger: {
      variable: "daily_precipitation",
      operator: "greater_than",
      threshold: Number(draft.threshold),
    },
    payout: { strategy: "binary", amount: draft.payout, currency: "GBP" },
    annual_coverage_limit: { amount: draft.annualLimit, currency: "GBP" },
  };
}

export function policyKey(policy: PolicyRequest): string {
  function wholePence(value: string): string {
    const [whole, fraction = ""] = value.split(".");
    return whole + "." + fraction.padEnd(2, "0");
  }
  return JSON.stringify([
    policy.location.name,
    policy.location.latitude,
    policy.location.longitude,
    policy.location.timezone,
    policy.coverage_start,
    policy.coverage_end,
    policy.trigger.variable,
    policy.trigger.operator,
    policy.trigger.threshold,
    policy.payout.strategy,
    policy.payout.currency,
    wholePence(policy.payout.amount),
    wholePence(policy.annual_coverage_limit.amount),
  ]);
}
