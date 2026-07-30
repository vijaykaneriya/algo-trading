import type { Wallet } from '@features/dashboard/models/broker.model';
import type { MarginUtilization } from '@features/risk-center/models/risk-margin.model';

/** Pure derivation from real `Wallet` fields — see `risk-margin.model.ts` for the exact formula and its "current, not projected" scope. */
export function computeMarginUtilization(wallet: Wallet): MarginUtilization {
  return {
    availableMargin: wallet.available_margin,
    blockedMargin: wallet.blocked_margin,
    netWorth: wallet.net_worth,
    usedMarginPercent: wallet.net_worth > 0 ? (wallet.blocked_margin / wallet.net_worth) * 100 : null,
  };
}
