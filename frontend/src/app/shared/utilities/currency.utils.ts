/** Pure currency formatting — INR by default (the platform's own trading currency), formatter is swappable per call. */

export function formatCurrency(value: number, currency = 'INR', fractionDigits = 2): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency,
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(value);
}

/** Compact form for dense tables/cards — e.g. ₹1.2L, ₹3.4Cr (Indian numbering). */
export function formatCurrencyCompact(value: number, currency = 'INR'): string {
  const absolute = Math.abs(value);
  const sign = value < 0 ? '-' : '';
  const symbol = new Intl.NumberFormat('en-IN', { style: 'currency', currency })
    .formatToParts(0)
    .find((part) => part.type === 'currency')?.value ?? '';

  if (absolute >= 1_00_00_000) {
    return `${sign}${symbol}${(absolute / 1_00_00_000).toFixed(2)}Cr`;
  }
  if (absolute >= 1_00_000) {
    return `${sign}${symbol}${(absolute / 1_00_000).toFixed(2)}L`;
  }
  if (absolute >= 1_000) {
    return `${sign}${symbol}${(absolute / 1_000).toFixed(2)}K`;
  }
  return formatCurrency(value, currency);
}
