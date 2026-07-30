/** Generic CSV export helpers — extracted from what were three near-identical feature-local copies (decision-center, risk-center, and now order-center). Feature `utils/*-export.util.ts` files stay as thin wrappers supplying their own column spec, not duplicating escapeCsvCell()/toCsv() itself. */

export interface CsvColumn<T> {
  header: string;
  value: (row: T) => string;
}

export function escapeCsvCell(value: string): string {
  return /[",\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value;
}

export function toCsv<T>(rows: T[], columns: CsvColumn<T>[]): string {
  const header = columns.map((c) => escapeCsvCell(c.header)).join(',');
  const lines = rows.map((row) => columns.map((c) => escapeCsvCell(c.value(row))).join(','));
  return [header, ...lines].join('\n');
}
