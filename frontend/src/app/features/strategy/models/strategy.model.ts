/**
 * Verified against `backend/src/api/v1/schemas/strategy.py`. `status`/
 * `health` are already the exact presentation vocabulary the spec asks
 * for (RUNNING/PAUSED/DISABLED/INITIALIZING/WAITING,
 * HEALTHY/WARNING/ERROR/OFFLINE) — no further relabeling layer, just
 * tone mapping (see `strategy-status.util.ts`).
 */
export type StrategyStatus = 'INITIALIZING' | 'RUNNING' | 'PAUSED' | 'DISABLED' | 'WAITING';
export type StrategyHealth = 'HEALTHY' | 'WARNING' | 'ERROR' | 'OFFLINE';

export interface RawStrategyConfig {
  priority: number;
  max_positions: number;
  max_trades_per_day: number;
  trading_session: string;
  risk_profile: string;
  cooldown_seconds: number;
  execution_mode: string;
}

export interface RawStrategy {
  id: string;
  name: string;
  description: string | null;
  category: string;
  version: string;
  owner: string | null;
  status: StrategyStatus;
  health: StrategyHealth;
  is_registered: boolean;
  config: RawStrategyConfig;
  created_at: string;
  updated_at: string;
  /**
   * Strategy Builder Framework (Step S1) additions — kept loosely typed
   * here (`Record<string, unknown>`, not the builder's own rich
   * `StrategyDefinition`) so this shared model has no dependency on
   * `features/strategy-builder`. `builder_definition === null` is the
   * authoritative "not authored by the builder" signal (e.g. every
   * pre-registered class-based strategy like Demo).
   */
  builder_status: string;
  builder_definition: Record<string, unknown> | null;
}

export interface RawStrategyListResponse {
  count: number;
  strategies: RawStrategy[];
}

export interface RawStrategyStatistics {
  strategy_name: string;
  signals_generated: number;
  approved: number | null;
  rejected: number | null;
  executed: number;
  success_rate: number | null;
  win_ratio: number | null;
  avg_holding_time_seconds: number | null;
  avg_profit: number | null;
  avg_loss: number | null;
  last_execution: string | null;
}

export interface RawStrategySignal {
  id: string;
  timestamp: string;
  instrument: string;
  strategy_name: string;
  signal_type: string;
  confidence: number | null;
  decision_status: string | null;
  execution_status: string | null;
  reason: string[];
  current_state: string | null;
}

export interface StrategyConfig {
  priority: number;
  maxPositions: number;
  maxTradesPerDay: number;
  tradingSession: string;
  riskProfile: string;
  cooldownSeconds: number;
  executionMode: string;
}

export interface Strategy {
  id: string;
  name: string;
  description: string | null;
  category: string;
  version: string;
  owner: string | null;
  status: StrategyStatus;
  health: StrategyHealth;
  isRegistered: boolean;
  config: StrategyConfig;
  createdAt: Date;
  updatedAt: Date;
  builderStatus: string;
  builderDefinition: Record<string, unknown> | null;
}

export interface StrategyStatistics {
  strategyName: string;
  signalsGenerated: number;
  approved: number | null;
  rejected: number | null;
  executed: number;
  successRate: number | null;
  winRatio: number | null;
  avgHoldingTimeSeconds: number | null;
  avgProfit: number | null;
  avgLoss: number | null;
  lastExecution: Date | null;
}

export interface StrategySignal {
  id: string;
  timestamp: Date;
  instrument: string;
  strategyName: string;
  signalType: string;
  confidence: number | null;
  decisionStatus: string | null;
  executionStatus: string | null;
  reason: string[];
  currentState: string | null;
}

/** Every field PATCH /strategies/{name}/config accepts, all optional — only sent fields are changed (backend does `exclude_unset`). */
export type StrategyConfigPatch = Partial<StrategyConfig>;

export function toStrategyConfig(raw: RawStrategyConfig): StrategyConfig {
  return {
    priority: raw.priority,
    maxPositions: raw.max_positions,
    maxTradesPerDay: raw.max_trades_per_day,
    tradingSession: raw.trading_session,
    riskProfile: raw.risk_profile,
    cooldownSeconds: raw.cooldown_seconds,
    executionMode: raw.execution_mode,
  };
}

export function toStrategy(raw: RawStrategy): Strategy {
  return {
    id: raw.id,
    name: raw.name,
    description: raw.description,
    category: raw.category,
    version: raw.version,
    owner: raw.owner,
    status: raw.status,
    health: raw.health,
    isRegistered: raw.is_registered,
    config: toStrategyConfig(raw.config),
    createdAt: new Date(raw.created_at),
    updatedAt: new Date(raw.updated_at),
    builderStatus: raw.builder_status,
    builderDefinition: raw.builder_definition,
  };
}

export function toStrategyStatistics(raw: RawStrategyStatistics): StrategyStatistics {
  return {
    strategyName: raw.strategy_name,
    signalsGenerated: raw.signals_generated,
    approved: raw.approved,
    rejected: raw.rejected,
    executed: raw.executed,
    successRate: raw.success_rate,
    winRatio: raw.win_ratio,
    avgHoldingTimeSeconds: raw.avg_holding_time_seconds,
    avgProfit: raw.avg_profit,
    avgLoss: raw.avg_loss,
    lastExecution: raw.last_execution ? new Date(raw.last_execution) : null,
  };
}

export function toStrategySignal(raw: RawStrategySignal): StrategySignal {
  return {
    id: raw.id,
    timestamp: new Date(raw.timestamp),
    instrument: raw.instrument,
    strategyName: raw.strategy_name,
    signalType: raw.signal_type,
    confidence: raw.confidence,
    decisionStatus: raw.decision_status,
    executionStatus: raw.execution_status,
    reason: raw.reason,
    currentState: raw.current_state,
  };
}

/** Outbound PATCH body — the inverse of toStrategyConfig(), only for the fields actually being changed. */
export function toRawConfigPatch(patch: StrategyConfigPatch): Partial<RawStrategyConfig> {
  const raw: Partial<RawStrategyConfig> = {};
  if (patch.priority !== undefined) raw.priority = patch.priority;
  if (patch.maxPositions !== undefined) raw.max_positions = patch.maxPositions;
  if (patch.maxTradesPerDay !== undefined) raw.max_trades_per_day = patch.maxTradesPerDay;
  if (patch.tradingSession !== undefined) raw.trading_session = patch.tradingSession;
  if (patch.riskProfile !== undefined) raw.risk_profile = patch.riskProfile;
  if (patch.cooldownSeconds !== undefined) raw.cooldown_seconds = patch.cooldownSeconds;
  if (patch.executionMode !== undefined) raw.execution_mode = patch.executionMode;
  return raw;
}

/** WebSocket `category: "strategy"` payload for `type: "status_changed"` — the full StrategyResponse, mode="json"-serialized (see api/v1/routes/strategy.py). */
export function isRawStrategyPayload(payload: unknown): payload is RawStrategy {
  return (
    typeof payload === 'object' &&
    payload !== null &&
    'id' in payload &&
    'name' in payload &&
    'status' in payload &&
    'config' in payload
  );
}

/** WebSocket payload for `type: "config_updated"` — `{ name, config }` only, not a full Strategy. */
export interface ConfigUpdatedPayload {
  name: string;
  config: RawStrategyConfig;
}

export function isConfigUpdatedPayload(payload: unknown): payload is ConfigUpdatedPayload {
  return (
    typeof payload === 'object' &&
    payload !== null &&
    'name' in payload &&
    'config' in payload &&
    !('status' in payload)
  );
}
