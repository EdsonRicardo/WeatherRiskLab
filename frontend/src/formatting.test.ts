import { describe, expect, test } from "vitest";

import {
  compareGbp,
  coveragePercent,
  formatDateRange,
  formatGbp,
  DETAIL_SEPARATOR,
  formatPercent,
  roundDecimal,
} from "./formatting";

test("uses Unicode separators for civil date ranges and descriptive details", () => {
  expect(formatDateRange("2000-01-01", "2024-12-31")).toBe(
    "2000-01-01 \u2013 2024-12-31",
  );
  expect(DETAIL_SEPARATOR).toBe(" \u00b7 ");
});

describe("financial display", () => {
  test("formats and sorts exact money without a policy input ceiling", () => {
    expect(formatGbp("90071992547409931.25")).toBe(
      "\u00a390,071,992,547,409,931.25",
    );
    expect(compareGbp("90071992547409931.25", "90071992547409931.24")).toBe(1);
    expect(compareGbp("9.99", "10.00")).toBe(-1);
    expect(compareGbp("10.0", "10.00")).toBe(0);
  });

  test("preserves fractional pence and rounds only when requested", () => {
    expect(formatGbp("0.006666666666666666666666666666666667")).toBe(
      "\u00a30.006666666666666666666666666666666667",
    );
    expect(roundDecimal("0.006666666666666666666666666666666667", 4)).toBe(
      "0.0067",
    );
    expect(roundDecimal("99999999999999999.995", 2)).toBe("100000000000000000");
  });

  test("formats percentages from digits and uses exact pence for chart utilization", () => {
    expect(formatPercent("0.4")).toBe("40%");
    expect(formatPercent("0.12345678901234567890123456789")).toBe("12.35%");
    expect(coveragePercent("1.00", "3.00")).toBe(33.33);
    expect(coveragePercent("1000000000.00", "1000000000.00")).toBe(100);
  });
});
