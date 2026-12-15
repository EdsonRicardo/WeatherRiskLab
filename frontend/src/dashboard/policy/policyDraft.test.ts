import { expect, test } from "vitest";

import { LONDON_REFERENCE_POLICY } from "../../api/contracts";
import {
  draftFromPolicy,
  initialDraft,
  policyKey,
  toPolicyRequest,
  validateDraft,
} from "./policyDraft";

test("London preset preserves the canonical API payload", () => {
  const draft = draftFromPolicy(LONDON_REFERENCE_POLICY);
  expect(toPolicyRequest(draft)).toEqual({
    location: {
      name: "London, United Kingdom",
      latitude: 51.5074,
      longitude: -0.1278,
      timezone: "Europe/London",
    },
    coverage_start: "2000-01-01",
    coverage_end: "2024-12-31",
    trigger: {
      variable: "daily_precipitation",
      operator: "greater_than",
      threshold: 20,
    },
    payout: { strategy: "binary", amount: "10000.00", currency: "GBP" },
    annual_coverage_limit: { amount: "100000.00", currency: "GBP" },
  });
  expect(initialDraft().location).toBeNull();
});

test("validates years, input limits, threshold, and location", () => {
  const now = new Date("2026-06-01T12:00:00Z");
  const draft = draftFromPolicy(LONDON_REFERENCE_POLICY);
  expect(validateDraft(draft, now)).toEqual({});
  expect(
    validateDraft(
      {
        ...draft,
        startYear: "1999",
        threshold: "Infinity",
        payout: "1e2",
        annualLimit: "1000000000.01",
      },
      now,
    ),
  ).toHaveProperty("endYear");
  expect(
    validateDraft({ ...draft, threshold: "-1", payout: "100.001" }, now),
  ).toMatchObject({
    threshold: expect.any(String),
    payout: expect.any(String),
  });
  expect(
    validateDraft({ ...draft, endYear: "2026", startYear: "2020" }, now),
  ).toHaveProperty("endYear");
  expect(
    validateDraft(
      { ...draft, payout: "1000000000.00", annualLimit: "0.01" },
      now,
    ),
  ).toEqual({});
});

test("equivalent monetary representations identify the same policy", () => {
  expect(
    policyKey({
      ...LONDON_REFERENCE_POLICY,
      payout: { ...LONDON_REFERENCE_POLICY.payout, amount: "10000" },
    }),
  ).toBe(policyKey(LONDON_REFERENCE_POLICY));
});
