/** Pure percentage helpers. */

export function formatPercentage(value: number, fractionDigits = 2): string {
  return `${value.toFixed(fractionDigits)}%`;
}

/** value/base as a percentage — e.g. percentageOf(25, 200) -> 12.5. */
export function percentageOf(value: number, base: number): number {
  if (base === 0) {
    return 0;
  }
  return (value / base) * 100;
}

/** Percentage change from `from` to `to` — e.g. percentageChange(100, 110) -> 10. */
export function percentageChange(from: number, to: number): number {
  if (from === 0) {
    return 0;
  }
  return ((to - from) / Math.abs(from)) * 100;
}
