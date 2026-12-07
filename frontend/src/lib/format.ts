/** Number formatting helpers used across the dashboard. */

const grouped = new Intl.NumberFormat("en-US");

export const int = (value: number) => grouped.format(Math.round(value));

export const fixed = (value: number | null | undefined, digits = 3) =>
  value === null || value === undefined || Number.isNaN(value) ? "–" : value.toFixed(digits);

export const pct = (value: number, digits = 0) => `${(value * 100).toFixed(digits)}%`;

export const signed = (value: number, digits = 3) => `${value >= 0 ? "+" : "−"}${Math.abs(value).toFixed(digits)}`;

/** 3,400,000 -> "3.40M", 384,000 -> "384k". */
export function compact(value: number): string {
  if (Math.abs(value) >= 1e6) return `${(value / 1e6).toFixed(2)}M`;
  if (Math.abs(value) >= 1e3) return `${Math.round(value / 1e3)}k`;
  return String(Math.round(value));
}

/** Show a value with sensible precision: strings pass through, numbers lose trailing zeros. */
export function readable(value: number | string): string {
  if (typeof value === "string") return value;
  return grouped.format(Number(value.toFixed(1)));
}
