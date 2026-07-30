/**
 * Backend API path segments, relative to ApplicationEnvironment.apiBaseUrl.
 * Feature modules add their own segments here instead of inlining path
 * strings into services — DashboardService (Frontend Step 4) is the
 * first real consumer. Every value here was verified against the actual
 * backend route file it names, not assumed.
 */
export const API_PATHS = {
  orchestratorStatus: 'orchestrator/status',
  orchestratorHealth: 'orchestrator/health',
  orchestratorPause: 'orchestrator/pause',
  orchestratorResume: 'orchestrator/resume',
  orchestratorStart: 'orchestrator/start',
  orchestratorStop: 'orchestrator/stop',
  marketStatus: 'market/status',
  marketConnect: 'market/connect',
  marketDisconnect: 'market/disconnect',
  contextSession: 'context/session',
  contextRefresh: 'context/refresh',
  brokerWallet: 'broker/wallet',
  brokerPnl: 'broker/pnl',
  brokerOpenPositions: 'broker/open-positions',
  brokerOrders: 'broker/orders',
  brokerMode: 'broker/mode',
  brokerChangeMode: 'broker/change-mode',
  tradeOpen: 'trade/open',
  tradesHistory: 'trades/history',
  ordersHistory: 'orders/history',
  auditLogs: 'audit/logs',
  instrumentWatchlist: 'instrument/watchlist',
  instrumentUnderlyings: 'instrument/underlyings',
  scannerCandidates: 'scanner/candidates',
  strategies: 'strategies',
  strategiesRecentSignals: 'strategies/signals/recent',
  decisionCurrent: 'decision/current',
  decisionHistory: 'decision/history',
  decisionConfig: 'decision/config',
  riskHistory: 'risk/history',
  executionHistory: 'execution/history',
  riskConfig: 'risk/config',
  riskStatus: 'risk/status',
  riskViolations: 'risk/violations',
  riskLimits: 'risk/limits',
  executionOrders: 'execution/orders',
  executionCancel: 'execution/cancel',
  execution: 'execution',
} as const;
