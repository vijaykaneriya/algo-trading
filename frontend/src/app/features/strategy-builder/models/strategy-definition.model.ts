import type { ExitRulesSection, RuleSection } from '@features/strategy-builder/models/rule-block.model';

/**
 * Verified against `backend/src/api/v1/schemas/strategy_builder.py`.
 * Wire format is snake_case throughout (`entry_rules`, `market_selection`,
 * `supported_exchanges`, ...) per this codebase's established convention
 * — see that schema file's own docstring. `riskRules`/`positionSizing`/
 * `tradeManagement` are deliberately absent from both Raw and domain
 * shapes here — no editor exists for them in this step (see this
 * feature's README "Known gaps"); the backend's own definition schema
 * has no fields for them either, so there is nothing to round-trip.
 */
export interface RawStrategyMetadata {
  author: string | null;
  tags: string[];
  supported_exchanges: string[];
  supported_products: string[];
  supported_timeframes: string[];
  paper_enabled: boolean;
  live_enabled: boolean;
  priority: number;
}

export interface RawMarketSelection {
  exchange: string | null;
  segment: string | null;
  instrument_type: string | null;
  /** Deprecated — the raw Dhan security_id path. Still read for backward compatibility
   * (see decision_monitor.py::_legacy_market_selection); new strategies should use
   * underlying_type/underlying/trading_instrument below instead, auto-derived into this. */
  symbol: string | null;
  watchlist: string | null;
  scanner_source: string | null;
  trading_session: string | null;
  allowed_days: string[];
  market_context: string | null;

  // ── Instrument Selection & Option Resolution Framework ─────────
  underlying_type: string | null;
  underlying: string | null;
  trading_instrument: string | null;
  option_direction: string | null;
  strike_selection: string | null;
  strike_custom_offset: number | null;
  expiry_selection: string | null;
  expiry_custom_date: string | null;
}

export interface RawStrategyDefinition {
  metadata: RawStrategyMetadata;
  market_selection: RawMarketSelection;
  entry_rules: RuleSection;
  confirmation_rules: RuleSection;
  exit_rules: ExitRulesSection;
}

export interface StrategyMetadata {
  author: string | null;
  tags: string[];
  supportedExchanges: string[];
  supportedProducts: string[];
  supportedTimeframes: string[];
  paperEnabled: boolean;
  liveEnabled: boolean;
  priority: number;
}

export interface MarketSelection {
  exchange: string | null;
  segment: string | null;
  instrumentType: string | null;
  /** Deprecated — see RawMarketSelection.symbol. Auto-derived from `underlying` once set. */
  symbol: string | null;
  watchlist: string | null;
  scannerSource: string | null;
  tradingSession: string | null;
  allowedDays: string[];
  marketContext: string | null;

  // ── Instrument Selection & Option Resolution Framework ─────────
  underlyingType: string | null;
  underlying: string | null;
  tradingInstrument: string | null;
  optionDirection: string | null;
  strikeSelection: string | null;
  strikeCustomOffset: number | null;
  expirySelection: string | null;
  expiryCustomDate: string | null;
}

export interface StrategyDefinition {
  metadata: StrategyMetadata;
  marketSelection: MarketSelection;
  entryRules: RuleSection;
  confirmationRules: RuleSection;
  exitRules: ExitRulesSection;
}

export function toStrategyDefinition(raw: RawStrategyDefinition): StrategyDefinition {
  return {
    metadata: {
      author: raw.metadata.author,
      tags: raw.metadata.tags,
      supportedExchanges: raw.metadata.supported_exchanges,
      supportedProducts: raw.metadata.supported_products,
      supportedTimeframes: raw.metadata.supported_timeframes,
      paperEnabled: raw.metadata.paper_enabled,
      liveEnabled: raw.metadata.live_enabled,
      priority: raw.metadata.priority,
    },
    marketSelection: {
      exchange: raw.market_selection.exchange,
      segment: raw.market_selection.segment,
      instrumentType: raw.market_selection.instrument_type,
      symbol: raw.market_selection.symbol,
      watchlist: raw.market_selection.watchlist,
      scannerSource: raw.market_selection.scanner_source,
      tradingSession: raw.market_selection.trading_session,
      allowedDays: raw.market_selection.allowed_days,
      marketContext: raw.market_selection.market_context,
      underlyingType: raw.market_selection.underlying_type,
      underlying: raw.market_selection.underlying,
      tradingInstrument: raw.market_selection.trading_instrument,
      optionDirection: raw.market_selection.option_direction,
      strikeSelection: raw.market_selection.strike_selection,
      strikeCustomOffset: raw.market_selection.strike_custom_offset,
      expirySelection: raw.market_selection.expiry_selection,
      expiryCustomDate: raw.market_selection.expiry_custom_date,
    },
    entryRules: raw.entry_rules,
    confirmationRules: raw.confirmation_rules,
    exitRules: raw.exit_rules,
  };
}

/** Outbound shape for POST /strategies and PUT /strategies/{name}/definition — the inverse of toStrategyDefinition(). */
export function toRawStrategyDefinition(definition: StrategyDefinition): RawStrategyDefinition {
  return {
    metadata: {
      author: definition.metadata.author,
      tags: definition.metadata.tags,
      supported_exchanges: definition.metadata.supportedExchanges,
      supported_products: definition.metadata.supportedProducts,
      supported_timeframes: definition.metadata.supportedTimeframes,
      paper_enabled: definition.metadata.paperEnabled,
      live_enabled: definition.metadata.liveEnabled,
      priority: definition.metadata.priority,
    },
    market_selection: {
      exchange: definition.marketSelection.exchange,
      segment: definition.marketSelection.segment,
      instrument_type: definition.marketSelection.instrumentType,
      symbol: definition.marketSelection.symbol,
      watchlist: definition.marketSelection.watchlist,
      scanner_source: definition.marketSelection.scannerSource,
      trading_session: definition.marketSelection.tradingSession,
      allowed_days: definition.marketSelection.allowedDays,
      market_context: definition.marketSelection.marketContext,
      underlying_type: definition.marketSelection.underlyingType,
      underlying: definition.marketSelection.underlying,
      trading_instrument: definition.marketSelection.tradingInstrument,
      option_direction: definition.marketSelection.optionDirection,
      strike_selection: definition.marketSelection.strikeSelection,
      strike_custom_offset: definition.marketSelection.strikeCustomOffset,
      expiry_selection: definition.marketSelection.expirySelection,
      expiry_custom_date: definition.marketSelection.expiryCustomDate,
    },
    entry_rules: definition.entryRules,
    confirmation_rules: definition.confirmationRules,
    exit_rules: definition.exitRules,
  };
}
