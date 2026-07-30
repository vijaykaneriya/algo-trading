import { toCsv as toCsvGeneric } from '@shared/utilities/csv-export.utils';
import type { CsvColumn } from '@shared/utilities/csv-export.utils';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

const COLUMNS: CsvColumn<RiskEvaluation>[] = [
  { header: 'Timestamp', value: (v) => v.timestamp.toISOString() },
  { header: 'Status', value: (v) => v.status },
  { header: 'Rule', value: (v) => v.rule ?? '' },
  { header: 'Reason', value: (v) => v.reason ?? '' },
  { header: 'Risk Score', value: (v) => String(v.riskScore) },
];

/** Exports exactly the violation rows currently loaded in the browser — `/risk/violations` has no `limit` param, so this is the full unbounded list, not a lifetime export in any other sense. */
export function toCsv(rows: RiskEvaluation[]): string {
  return toCsvGeneric(rows, COLUMNS);
}
