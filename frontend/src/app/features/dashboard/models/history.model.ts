/**
 * `GET trades/history` / `GET orders/history` — DB-persisted history
 * (distinct from the in-memory `trade/open`/`broker/orders` endpoints),
 * matching `TradeHistoryResponse`/`OrderHistoryResponse` in
 * `backend/src/api/v1/schemas/database.py` exactly. This is the "Recent
 * Trades"/"Recent Orders" table's data source — real records, not a
 * live in-memory snapshot.
 */
export interface TradeHistoryEntry {
  id: string;
  trade_id: string;
  symbol: string;
  strategy_name: string;
  quantity: number;
  entry_price: number;
  exit_price: number;
  entry_time: string;
  exit_time: string;
  exit_reason: string;
  net_pnl: number;
}

export interface OrderHistoryEntry {
  id: string;
  broker_order_id: string;
  symbol: string;
  side: string;
  status: string;
  quantity: number;
  filled_price: number | null;
  placed_at: string;
}
