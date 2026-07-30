/**
 * Static, frontend-only option lists for the Instrument Selection &
 * Option Resolution Framework's Market Selection fields — same
 * "static catalog drives the generated form" pattern as
 * rule-catalog.constants.ts. Underlying Type/Trading Instrument/Option
 * Direction stay small enough to read as plain arrays here; Strike/Expiry
 * Selection get the same treatment purely because there are enough of
 * them (12 and 4) that a `@for` loop over this file reads better than
 * hand-writing that many `<option>` tags.
 *
 * Values here must match the backend's StrikeSelectionMode/
 * ExpirySelectionMode string enums exactly (domain/entities/
 * strike_selection.py, expiry_selection.py) — this is the wire format,
 * not a display-only label set.
 */

export interface SelectOption {
  value: string;
  label: string;
}

export const UNDERLYING_TYPE_OPTIONS: SelectOption[] = [
  { value: 'INDEX', label: 'Index' },
  { value: 'EQUITY', label: 'Equity (coming soon)' },
];

export const TRADING_INSTRUMENT_OPTIONS: SelectOption[] = [
  { value: 'UNDERLYING', label: 'Underlying (direct)' },
  { value: 'FUTURES', label: 'Futures (coming soon)' },
  { value: 'OPTIONS', label: 'Options' },
];

export const OPTION_DIRECTION_OPTIONS: SelectOption[] = [
  { value: 'SIGNAL_DECIDES', label: 'Signal decides' },
  { value: 'CALL_ONLY', label: 'CALL only' },
  { value: 'PUT_ONLY', label: 'PUT only' },
];

export const STRIKE_SELECTION_OPTIONS: SelectOption[] = [
  { value: 'ATM', label: 'ATM' },
  { value: 'ATM_PLUS_1', label: 'ATM +1' },
  { value: 'ATM_PLUS_2', label: 'ATM +2' },
  { value: 'ATM_PLUS_3', label: 'ATM +3' },
  { value: 'ATM_MINUS_1', label: 'ATM -1' },
  { value: 'ATM_MINUS_2', label: 'ATM -2' },
  { value: 'ATM_MINUS_3', label: 'ATM -3' },
  { value: 'ITM', label: 'ITM' },
  { value: 'DEEP_ITM', label: 'Deep ITM' },
  { value: 'OTM', label: 'OTM' },
  { value: 'DEEP_OTM', label: 'Deep OTM' },
  { value: 'CUSTOM_OFFSET', label: 'Custom Offset' },
];

export const EXPIRY_SELECTION_OPTIONS: SelectOption[] = [
  { value: 'CURRENT_WEEKLY', label: 'Current Weekly' },
  { value: 'NEXT_WEEKLY', label: 'Next Weekly' },
  { value: 'MONTHLY', label: 'Monthly' },
  { value: 'CUSTOM', label: 'Custom Expiry' },
];
