/**
 * Copied 1:1 from `backend/src/domain/entities/risk_event.py`'s
 * `RiskEventType` enum. `services/risk_publisher.py` computes these
 * correctly and in real time during `POST /risk/validate` — but only as
 * an in-process callback (`TradingOrchestrator._on_risk_event` /
 * a metrics counter). They are never persisted, never exposed via any
 * GET route, never broadcast. This type exists only so
 * `AlertsTabComponent` has an agreed-on shape for when a real
 * integration exists — no service method in this feature ever
 * constructs a `RiskAlert`. See this feature's README "Known data gaps."
 */
export type RiskAlertType = 'RISK_APPROVED' | 'RISK_REJECTED' | 'RISK_WARNING' | 'RISK_LIMIT_REACHED' | 'MARGIN_LOW' | 'DAILY_LIMIT_REACHED';

export interface RiskAlert {
  type: RiskAlertType;
  message: string;
  occurredAt: Date;
  symbol: string | null;
  strategyName: string | null;
}
