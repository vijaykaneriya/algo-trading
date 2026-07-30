import { toCsv as toCsvGeneric } from '@shared/utilities/csv-export.utils';
import type { CsvColumn } from '@shared/utilities/csv-export.utils';
import type { Decision } from '@features/decision-center/models/decision.model';

const COLUMNS: CsvColumn<Decision>[] = [
  { header: 'Timestamp', value: (d) => d.decisionTimestamp.toISOString() },
  { header: 'Status', value: (d) => d.status },
  { header: 'Instrument', value: (d) => d.instrument },
  { header: 'Underlying', value: (d) => d.underlying },
  { header: 'Strategy', value: (d) => d.strategyName },
  { header: 'Signal Direction', value: (d) => d.signalDirection },
  { header: 'Confidence Score', value: (d) => String(d.confidenceScore) },
  { header: 'Reason', value: (d) => d.decisionReasons.join('; ') },
];

/**
 * Exports exactly the rows currently loaded in the browser — labeled as
 * such in the toolbar (see `decision-toolbar.component.ts`), since
 * `/decision/history` is bounded (`HISTORY_FETCH_LIMIT`) and volatile
 * (reset on backend restart), not a lifetime export.
 */
export function toCsv(rows: Decision[]): string {
  return toCsvGeneric(rows, COLUMNS);
}
