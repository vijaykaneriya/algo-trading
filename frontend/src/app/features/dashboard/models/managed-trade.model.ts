/**
 * `GET trade/open` — a trimmed view of `ManagedTradeResponse` (the
 * backend's full response has ~20 fields including partial-exit ladders
 * and target indices; the dashboard only needs enough to show an "open
 * positions" count and a compact summary — a future dedicated Trades
 * page models the full shape itself when it needs it, rather than this
 * dashboard carrying fields nothing here displays).
 */
export type TradeStatus = 'OPEN' | 'PARTIALLY_EXITED' | string;

export interface ManagedTrade {
  trade_id: string;
  symbol: string;
  strategy_name: string;
  status: TradeStatus;
  remaining_quantity: number;
  entry_price: number;
  current_price: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_pnl: number;
  entry_time: string;
}
