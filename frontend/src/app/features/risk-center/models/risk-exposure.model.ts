/**
 * Client-aggregated view-model — NOT returned by any backend endpoint.
 * Computed by `utils/risk-exposure.util.ts::aggregateExposure()` from
 * real `GET broker/open-positions` data, using the exact formula
 * `backend/src/services/risk_context_builder.py` uses internally:
 * `notional = current_price × quantity` (lines ~87, ~92), and
 * `underlying = symbol.split('-')[0]` — the backend's own "best-effort
 * parse of this system's trading_symbol format" (its words, carried
 * forward verbatim; `Position` itself carries no separate underlying
 * field). Pure arithmetic aggregation, no thresholds or pass/fail
 * judgment — every consumer of this model MUST label it as
 * client-derived, never presented as an authoritative backend figure.
 * Distinct from `RiskLimitsSnapshot.portfolioExposurePercent`, which
 * IS genuinely backend-computed — do not conflate the two.
 */
export interface ExposureByInstrument {
  symbol: string;
  notional: number;
  positionCount: number;
}

export interface ExposureByStrategy {
  strategyName: string;
  notional: number;
  positionCount: number;
}

export interface ExposureByUnderlying {
  underlying: string;
  notional: number;
  positionCount: number;
}

export interface PortfolioExposureAggregate {
  totalNotional: number;
  positionCount: number;
  byInstrument: ExposureByInstrument[];
  byStrategy: ExposureByStrategy[];
  byUnderlying: ExposureByUnderlying[];
  /** When this aggregate was computed — a client bookkeeping fact, not a backend timestamp. */
  asOf: Date;
}
