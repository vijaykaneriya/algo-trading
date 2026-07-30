import type { BrokerPosition } from '@features/dashboard/models/broker.model';
import type {
  ExposureByInstrument,
  ExposureByStrategy,
  ExposureByUnderlying,
  PortfolioExposureAggregate,
} from '@features/risk-center/models/risk-exposure.model';

/** Best-effort parse of this system's `"{underlying}-{expiry}-{strike}-{type}"` trading_symbol format — mirrors `backend/src/services/risk_context_builder.py::underlying_of()` exactly, including its own "best-effort" caveat. */
function underlyingOf(symbol: string): string {
  return symbol.split('-')[0] ?? symbol;
}

function notionalOf(position: BrokerPosition): number {
  return position.current_price * position.quantity;
}

/**
 * Pure aggregation over real, live positions — `notional = current_price
 * × quantity`, the exact formula `risk_context_builder.py` uses
 * internally. No thresholds, no pass/fail judgment. Every caller must
 * label the result as client-derived (see `risk-exposure.model.ts`).
 */
export function aggregateExposure(positions: BrokerPosition[]): PortfolioExposureAggregate {
  const byInstrumentMap = new Map<string, { notional: number; positionCount: number }>();
  const byStrategyMap = new Map<string, { notional: number; positionCount: number }>();
  const byUnderlyingMap = new Map<string, { notional: number; positionCount: number }>();
  let totalNotional = 0;

  for (const position of positions) {
    const notional = notionalOf(position);
    totalNotional += notional;

    accumulate(byInstrumentMap, position.symbol, notional);
    accumulate(byStrategyMap, position.strategy_name, notional);
    accumulate(byUnderlyingMap, underlyingOf(position.symbol), notional);
  }

  const byInstrument: ExposureByInstrument[] = [...byInstrumentMap.entries()].map(([symbol, v]) => ({ symbol, ...v }));
  const byStrategy: ExposureByStrategy[] = [...byStrategyMap.entries()].map(([strategyName, v]) => ({ strategyName, ...v }));
  const byUnderlying: ExposureByUnderlying[] = [...byUnderlyingMap.entries()].map(([underlying, v]) => ({ underlying, ...v }));

  return {
    totalNotional,
    positionCount: positions.length,
    byInstrument,
    byStrategy,
    byUnderlying,
    asOf: new Date(),
  };
}

function accumulate(map: Map<string, { notional: number; positionCount: number }>, key: string, notional: number): void {
  const existing = map.get(key);
  if (existing) {
    existing.notional += notional;
    existing.positionCount += 1;
  } else {
    map.set(key, { notional, positionCount: 1 });
  }
}
