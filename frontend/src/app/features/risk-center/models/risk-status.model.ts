import type { RawRiskConfig, RiskConfig } from '@features/risk-center/models/risk-config.model';
import { toRiskConfig } from '@features/risk-center/models/risk-config.model';

/**
 * Verified against `backend/src/api/v1/schemas/risk.py`'s `RiskStatusResponse`.
 * Named `RiskEngineStatus` (not `RiskStatus`) to avoid colliding with the
 * `RiskStatus` union (`'APPROVED'|'REJECTED'|'WAIT'`) already exported by
 * `decision-center/models/risk-evaluation.model.ts` and reused here.
 */
export interface RawRiskStatus {
  market_open: boolean;
  within_trading_hours: boolean;
  /** Bare "HH:MM:SS" IST time string — no date component to attach it to, never parsed into a Date. */
  current_time_ist: string;
  violations_recorded: number;
  config: RawRiskConfig;
}

export interface RiskEngineStatus {
  marketOpen: boolean;
  withinTradingHours: boolean;
  currentTimeIst: string;
  violationsRecorded: number;
  config: RiskConfig;
}

export function toRiskEngineStatus(raw: RawRiskStatus): RiskEngineStatus {
  return {
    marketOpen: raw.market_open,
    withinTradingHours: raw.within_trading_hours,
    currentTimeIst: raw.current_time_ist,
    violationsRecorded: raw.violations_recorded,
    config: toRiskConfig(raw.config),
  };
}
