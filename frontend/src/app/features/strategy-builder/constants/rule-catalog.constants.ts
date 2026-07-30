/**
 * Static, frontend-only catalog of rule *types* the visual builder can
 * compose — purely presentational (drives the Block Palette + Property
 * Panel's generated form). Deliberately NOT backed by any backend
 * discovery endpoint: per the spec's own "do not implement indicators
 * now, framework only" instruction, and confirmed during this step's
 * backend research that no rule/indicator discovery API exists anywhere
 * (each real indicator in `indicators/` is wired into its own engine at
 * startup, not exposed generically). Selecting "EMA Cross" here produces
 * a `RuleBlock{ type: 'EMA_CROSS', params: {...} }` — real, persisted,
 * versioned JSON — but nothing on the backend interprets `type` yet.
 */

export type RuleParamInputType = 'number' | 'text' | 'select' | 'boolean';

export interface RuleParamField {
  key: string;
  label: string;
  help: string;
  inputType: RuleParamInputType;
  options?: string[];
  defaultValue: unknown;
}

export interface RuleCatalogEntry {
  type: string;
  label: string;
  description: string;
  params: RuleParamField[];
}

function period(key: string, label: string, help: string, defaultValue: number): RuleParamField {
  return { key, label, help, inputType: 'number', defaultValue };
}

export const ENTRY_RULE_CATALOG: RuleCatalogEntry[] = [
  {
    type: 'EMA_CROSS',
    label: 'EMA Cross',
    description: 'Fast EMA crossing above/below a slow EMA.',
    params: [
      period('fastPeriod', 'Fast Period', 'Number of candles used for the fast (more reactive) EMA.', 9),
      period('slowPeriod', 'Slow Period', 'Number of candles used for the slow EMA — should be larger than the fast period.', 21),
    ],
  },
  {
    type: 'PRICE_BREAKOUT',
    label: 'Price Breakout',
    description: 'Price breaking above/below a reference level.',
    params: [
      period('lookbackPeriod', 'Lookback Period', 'Number of candles used to compute the reference high/low level.', 20),
      { key: 'direction', label: 'Direction', help: 'Whether price must break ABOVE or BELOW the reference level to trigger.', inputType: 'select', options: ['ABOVE', 'BELOW'], defaultValue: 'ABOVE' },
    ],
  },
  {
    type: 'VOLUME_BREAKOUT',
    label: 'Volume Breakout',
    description: 'Volume exceeding a multiple of its recent average.',
    params: [
      period('lookbackPeriod', 'Lookback Period', 'Number of candles used to compute the average volume baseline.', 20),
      { key: 'multiplier', label: 'Volume Multiplier', help: 'How many times the average volume current volume must exceed to trigger.', inputType: 'number', defaultValue: 2 },
    ],
  },
  {
    type: 'RSI',
    label: 'RSI',
    description: 'Relative Strength Index crossing a threshold.',
    params: [
      period('period', 'Period', 'Number of candles used to compute the RSI value.', 14),
      { key: 'threshold', label: 'Threshold', help: 'RSI level that triggers the rule when crossed.', inputType: 'number', defaultValue: 30 },
    ],
  },
  {
    type: 'MACD',
    label: 'MACD',
    description: 'MACD line crossing its signal line.',
    params: [
      period('fastPeriod', 'Fast Period', 'Fast EMA period feeding the MACD line.', 12),
      period('slowPeriod', 'Slow Period', 'Slow EMA period feeding the MACD line.', 26),
      period('signalPeriod', 'Signal Period', 'EMA period used for the MACD signal line.', 9),
    ],
  },
  {
    type: 'VWAP',
    label: 'VWAP',
    description: 'Price crossing the Volume Weighted Average Price.',
    params: [{ key: 'direction', label: 'Direction', help: 'Whether price must cross ABOVE or BELOW the VWAP to trigger.', inputType: 'select', options: ['ABOVE', 'BELOW'], defaultValue: 'ABOVE' }],
  },
  {
    type: 'SUPERTREND',
    label: 'SuperTrend',
    description: 'SuperTrend indicator direction change.',
    params: [
      period('period', 'ATR Period', 'Number of candles used for the underlying ATR calculation.', 10),
      { key: 'multiplier', label: 'Multiplier', help: 'ATR multiplier controlling how far the SuperTrend band sits from price.', inputType: 'number', defaultValue: 3 },
    ],
  },
  {
    type: 'DONCHIAN',
    label: 'Donchian Channel',
    description: 'Price breaking the Donchian channel high/low.',
    params: [period('period', 'Period', "Number of candles used to compute the channel's high/low.", 20)],
  },
  {
    type: 'ATR',
    label: 'ATR',
    description: 'Average True Range exceeding a threshold.',
    params: [
      period('period', 'Period', 'Number of candles used to compute Average True Range.', 14),
      { key: 'threshold', label: 'Threshold', help: 'ATR value that triggers the rule when exceeded.', inputType: 'number', defaultValue: 1.5 },
    ],
  },
  {
    type: 'CUSTOM',
    label: 'Custom Rule',
    description: 'A free-form rule described in plain text — no built-in evaluation.',
    params: [{ key: 'description', label: 'Description', help: 'Free text describing this rule — not evaluated by any engine, documentation only.', inputType: 'text', defaultValue: '' }],
  },
];

export const CONFIRMATION_RULE_CATALOG: RuleCatalogEntry[] = [
  {
    type: 'TREND_CONFIRMATION',
    label: 'Trend Confirmation',
    description: 'Confirms the prevailing trend direction.',
    params: [period('period', 'Period', 'Number of candles used to determine the prevailing trend.', 50)],
  },
  {
    type: 'VOLUME_CONFIRMATION',
    label: 'Volume Confirmation',
    description: 'Confirms adequate volume behind the move.',
    params: [{ key: 'minVolume', label: 'Minimum Volume', help: 'Minimum volume required for the move to be considered confirmed.', inputType: 'number', defaultValue: 100000 }],
  },
  {
    type: 'HIGHER_TIMEFRAME_CONFIRMATION',
    label: 'Higher Timeframe Confirmation',
    description: 'Confirms alignment with a higher timeframe.',
    params: [{ key: 'timeframe', label: 'Timeframe', help: 'The higher timeframe this rule checks for alignment.', inputType: 'select', options: ['5m', '15m', '1h', '1d'], defaultValue: '15m' }],
  },
  {
    type: 'MARKET_BREADTH',
    label: 'Market Breadth',
    description: 'Confirms broad market participation.',
    params: [{ key: 'minAdvanceDeclineRatio', label: 'Min Advance/Decline Ratio', help: 'Minimum advance/decline ratio required across the broader market.', inputType: 'number', defaultValue: 1.5 }],
  },
  {
    type: 'VOLATILITY_FILTER',
    label: 'Volatility Filter',
    description: 'Filters out excessively volatile conditions.',
    params: [{ key: 'maxAtrPercent', label: 'Max ATR %', help: 'Maximum ATR, as a percent of price, allowed before this filter blocks entry.', inputType: 'number', defaultValue: 2 }],
  },
  {
    type: 'CUSTOM_CONFIRMATION',
    label: 'Custom Confirmation',
    description: 'A free-form confirmation described in plain text — no built-in evaluation.',
    params: [{ key: 'description', label: 'Description', help: 'Free text describing this confirmation — not evaluated by any engine, documentation only.', inputType: 'text', defaultValue: '' }],
  },
];

export const EXIT_RULE_CATALOG: RuleCatalogEntry[] = [
  {
    type: 'FIXED_TARGET',
    label: 'Fixed Target',
    description: 'Exit at a fixed profit percentage.',
    params: [{ key: 'percent', label: 'Target %', help: 'Profit percentage at which the position exits.', inputType: 'number', defaultValue: 2 }],
  },
  {
    type: 'MULTIPLE_TARGETS',
    label: 'Multiple Targets',
    description: 'Scale out across several profit levels.',
    params: [{ key: 'targets', label: 'Target %s (comma-separated)', help: 'Comma-separated profit percentages to scale out at, in order.', inputType: 'text', defaultValue: '1,2,3' }],
  },
  {
    type: 'TRAILING_STOP',
    label: 'Trailing Stop',
    description: 'Trail the stop as price moves favorably.',
    params: [{ key: 'trailPercent', label: 'Trail %', help: 'How far behind the best price reached the trailing stop follows.', inputType: 'number', defaultValue: 1 }],
  },
  {
    type: 'TIME_EXIT',
    label: 'Time Exit',
    description: 'Exit after a maximum holding duration.',
    params: [{ key: 'maxMinutes', label: 'Max Holding (minutes)', help: 'Maximum minutes to hold the position before forcing an exit.', inputType: 'number', defaultValue: 60 }],
  },
  {
    type: 'EMA_EXIT',
    label: 'EMA Exit',
    description: 'Exit when price crosses back through an EMA.',
    params: [period('period', 'Period', 'Number of candles for the EMA that triggers this exit.', 21)],
  },
  {
    type: 'ATR_EXIT',
    label: 'ATR Exit',
    description: 'Exit at a multiple of ATR from entry.',
    params: [
      period('period', 'ATR Period', 'Number of candles used to compute ATR for this exit.', 14),
      { key: 'multiplier', label: 'Multiplier', help: 'ATR multiplier controlling how far the exit level sits from entry.', inputType: 'number', defaultValue: 2 },
    ],
  },
  {
    type: 'BREAK_EVEN',
    label: 'Break-even',
    description: 'Move the stop to break-even once in profit.',
    params: [{ key: 'triggerPercent', label: 'Trigger %', help: 'Profit percentage that must be reached before the stop moves to break-even.', inputType: 'number', defaultValue: 1 }],
  },
  {
    type: 'CUSTOM_EXIT',
    label: 'Custom Exit',
    description: 'A free-form exit rule described in plain text — no built-in evaluation.',
    params: [{ key: 'description', label: 'Description', help: 'Free text describing this exit — not evaluated by any engine, documentation only.', inputType: 'text', defaultValue: '' }],
  },
];

export function findCatalogEntry(catalog: RuleCatalogEntry[], type: string): RuleCatalogEntry | undefined {
  return catalog.find((entry) => entry.type === type);
}
