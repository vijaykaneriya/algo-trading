/** `GET broker/wallet` — matches `WalletResponse` in `backend/src/api/v1/schemas/broker.py` exactly. */
export interface Wallet {
  initial_capital: number;
  current_balance: number;
  available_margin: number;
  blocked_margin: number;
  realised_profit: number;
  unrealised_profit: number;
  total_charges: number;
  net_worth: number;
}

export type TradingMode = 'PAPER' | 'LIVE';

/** `GET broker/mode` / `POST broker/change-mode` — matches `StatusResponse`. */
export interface BrokerModeStatus {
  status: string;
  is_active: boolean;
  mode: TradingMode;
}

/** `GET broker/pnl` — matches `PnLResponse`. No separate "daily profit/loss" split exists on the backend; realised vs. unrealised is the real distinction it tracks. */
export interface PnLSummary {
  realised_pnl: number;
  unrealised_pnl: number;
  total_charges: number;
  net_pnl: number;
  trade_count: number;
  winning_trades: number;
  losing_trades: number;
  win_rate_percent: number;
}

export type OrderSide = 'BUY' | 'SELL';
export type OrderType = 'MARKET' | 'LIMIT' | 'STOP_LOSS' | 'STOP_LOSS_MARKET';
export type OrderStatus =
  | 'PENDING'
  | 'SUBMITTED'
  | 'OPEN'
  | 'ACCEPTED'
  | 'PARTIALLY_FILLED'
  | 'FILLED'
  | 'REJECTED'
  | 'CANCELLED'
  | 'FAILED'
  | 'TIMEOUT';

/** `GET broker/orders` — matches `OrderResponse`. */
export interface BrokerOrder {
  order_id: string;
  symbol: string;
  side: OrderSide;
  order_type: OrderType;
  quantity: number;
  strategy_name: string;
  status: OrderStatus;
  created_at: string;
  limit_price: number | null;
  filled_price: number | null;
  filled_quantity: number | null;
  filled_at: string | null;
  rejection_reason: string | null;
}

export type PositionStatus = 'OPEN' | 'CLOSED';

/** `GET broker/open-positions` — matches `PositionResponse`. */
export interface BrokerPosition {
  symbol: string;
  strategy_name: string;
  option_type: 'CE' | 'PE' | null;
  expiry: string | null;
  strike_price: number | null;
  quantity: number;
  entry_price: number;
  current_price: number;
  average_price: number;
  current_pnl: number;
  entry_time: string;
  status: PositionStatus;
  target_price: number;
  stop_loss_price: number;
  trailing_stop_price: number | null;
}
