export const GBP_SYMBOL = "\u00a3";
export const DETAIL_SEPARATOR = " \u00b7 ";

export function formatDateRange(start: string, end: string): string {
  return start + " \u2013 " + end;
}

const integer = new Intl.NumberFormat("en-GB");

export function formatCount(value: number): string {
  return integer.format(value);
}

export function toPence(value: string): bigint {
  const [whole, fraction = ""] = value.split(".");
  return BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0"));
}

export function compareGbp(left: string, right: string): number {
  const difference = toPence(left) - toPence(right);
  return difference === 0n ? 0 : difference < 0n ? -1 : 1;
}

export function formatGbp(value: string): string {
  const [whole, fraction = ""] = value.split(".");
  return (
    GBP_SYMBOL + integer.format(BigInt(whole)) + "." + fraction.padEnd(2, "0")
  );
}

export function roundDecimal(value: string, places: number): string {
  const [whole, fraction = ""] = value.split(".");
  const kept = fraction.slice(0, places).padEnd(places, "0");
  const rounded =
    BigInt(whole + kept) + ((fraction[places] ?? "0") >= "5" ? 1n : 0n);
  if (places === 0) return rounded.toString();
  const digits = rounded.toString().padStart(places + 1, "0");
  const tail = digits.slice(-places).replace(/0+$/, "");
  return digits.slice(0, -places) + (tail ? "." + tail : "");
}

export function formatPercent(ratio: string, places = 2): string {
  const [whole, fraction = ""] = ratio.split(".");
  const shifted = BigInt(
    whole + fraction.slice(0, 2).padEnd(2, "0"),
  ).toString();
  return roundDecimal(shifted + "." + fraction.slice(2), places) + "%";
}

export function coveragePercent(paid: string, limit: string): number {
  const limitPence = toPence(limit);
  if (!limitPence) return 0;
  const hundredths = (toPence(paid) * 10_000n + limitPence / 2n) / limitPence;
  return Number(hundredths) / 100;
}
