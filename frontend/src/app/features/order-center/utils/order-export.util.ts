import { toCsv as toCsvGeneric } from '@shared/utilities/csv-export.utils';
import type { CsvColumn } from '@shared/utilities/csv-export.utils';
import type { Order } from '@features/order-center/models/order.model';

const COLUMNS: CsvColumn<Order>[] = [
  { header: 'Order ID', value: (o) => o.id },
  { header: 'Broker Order ID', value: (o) => o.brokerOrderId },
  { header: 'Symbol', value: (o) => o.symbol },
  { header: 'Side', value: (o) => o.side },
  { header: 'Status', value: (o) => o.status },
  { header: 'Quantity', value: (o) => String(o.quantity) },
  { header: 'Filled Price', value: (o) => (o.filledPrice !== null ? String(o.filledPrice) : '') },
  { header: 'Placed At', value: (o) => o.placedAt.toISOString() },
];

/** Exports exactly the order rows currently loaded in the browser (`ORDERS_FETCH_LIMIT`, resets on backend restart) — not a lifetime export. */
export function toCsv(rows: Order[]): string {
  return toCsvGeneric(rows, COLUMNS);
}
