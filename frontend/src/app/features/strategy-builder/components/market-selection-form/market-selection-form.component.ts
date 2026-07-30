import { ChangeDetectionStrategy, Component, effect, inject, input, output, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule } from '@angular/forms';

import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import type { IndexUnderlying } from '@features/strategy-builder/models/index-underlying.model';
import type { MarketSelection } from '@features/strategy-builder/models/strategy-definition.model';
import {
  EXPIRY_SELECTION_OPTIONS,
  OPTION_DIRECTION_OPTIONS,
  STRIKE_SELECTION_OPTIONS,
  TRADING_INSTRUMENT_OPTIONS,
  UNDERLYING_TYPE_OPTIONS,
} from '@features/strategy-builder/constants/instrument-resolution.constants';

interface MarketSelectionFormValue {
  exchange: string;
  segment: string;
  instrumentType: string;
  symbol: string;
  watchlist: string;
  scannerSource: string;
  tradingSession: string;
  allowedDaysCsv: string;
  marketContext: string;
  underlyingType: string;
  underlying: string;
  tradingInstrument: string;
  optionDirection: string;
  strikeSelection: string;
  /** Angular's NumberValueAccessor takes over automatically for `<input type="number">` bound
   * via formControlName — the control's real runtime value is `number | null`, never a string,
   * regardless of this interface modeling every other field as one. */
  strikeCustomOffset: number | null;
  expirySelection: string;
  expiryCustomDate: string;
}

function toFormValue(selection: MarketSelection): MarketSelectionFormValue {
  return {
    exchange: selection.exchange ?? '',
    segment: selection.segment ?? '',
    instrumentType: selection.instrumentType ?? '',
    symbol: selection.symbol ?? '',
    watchlist: selection.watchlist ?? '',
    scannerSource: selection.scannerSource ?? '',
    tradingSession: selection.tradingSession ?? '',
    allowedDaysCsv: selection.allowedDays.join(', '),
    marketContext: selection.marketContext ?? '',
    underlyingType: selection.underlyingType ?? '',
    underlying: selection.underlying ?? '',
    tradingInstrument: selection.tradingInstrument ?? '',
    optionDirection: selection.optionDirection ?? '',
    strikeSelection: selection.strikeSelection ?? '',
    strikeCustomOffset: selection.strikeCustomOffset,
    expirySelection: selection.expirySelection ?? '',
    expiryCustomDate: selection.expiryCustomDate ?? '',
  };
}

function fromFormValue(value: MarketSelectionFormValue): MarketSelection {
  return {
    exchange: value.exchange.trim() || null,
    segment: value.segment.trim() || null,
    instrumentType: value.instrumentType.trim() || null,
    symbol: value.symbol.trim() || null,
    watchlist: value.watchlist.trim() || null,
    scannerSource: value.scannerSource.trim() || null,
    tradingSession: value.tradingSession.trim() || null,
    allowedDays: value.allowedDaysCsv
      .split(',')
      .map((s) => s.trim().toUpperCase())
      .filter((s) => s.length > 0),
    marketContext: value.marketContext.trim() || null,
    underlyingType: value.underlyingType.trim() || null,
    underlying: value.underlying.trim() || null,
    tradingInstrument: value.tradingInstrument.trim() || null,
    optionDirection: value.optionDirection.trim() || null,
    strikeSelection: value.strikeSelection.trim() || null,
    strikeCustomOffset: value.strikeCustomOffset,
    expirySelection: value.expirySelection.trim() || null,
    expiryCustomDate: value.expiryCustomDate.trim() || null,
  };
}

/**
 * Same Reactive Form convention as `StrategyMetadataFormComponent` for the original flat
 * fields. The Instrument Selection & Option Resolution Framework fields below are this
 * codebase's first cascading-dropdown form: Underlying Type gates which Underlying options
 * are meaningful (Index -> the real, server-driven `underlyings()` list; Equity -> a documented
 * placeholder, not yet resolvable), and Trading Instrument gates whether Option Direction/
 * Strike/Expiry selection show at all (only for OPTIONS — matches this codebase's own
 * "placeholder != non-functional" convention for the not-yet-real Equity/Futures choices).
 *
 * `symbol` is now read-only display, not a free-typed field — the frontend never knows a raw
 * Dhan security_id by design; the backend derives and persists it from `underlying` at deploy
 * time (see StrategyRegistryService._ensure_symbol_from_underlying()). Kept in the form purely
 * so an already-deployed strategy's resolved value round-trips visibly, and so a legacy
 * strategy's pre-framework symbol is still shown honestly.
 */
@Component({
  selector: 'app-market-selection-form',
  standalone: true,
  imports: [ReactiveFormsModule, InfoIconComponent],
  templateUrl: './market-selection-form.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MarketSelectionFormComponent {
  readonly selection = input.required<MarketSelection>();
  readonly underlyings = input<IndexUnderlying[]>([]);

  readonly changed = output<MarketSelection>();

  protected readonly underlyingTypeOptions = UNDERLYING_TYPE_OPTIONS;
  protected readonly tradingInstrumentOptions = TRADING_INSTRUMENT_OPTIONS;
  protected readonly optionDirectionOptions = OPTION_DIRECTION_OPTIONS;
  protected readonly strikeSelectionOptions = STRIKE_SELECTION_OPTIONS;
  protected readonly expirySelectionOptions = EXPIRY_SELECTION_OPTIONS;

  private readonly fb = inject(NonNullableFormBuilder);

  protected readonly form = this.fb.group({
    exchange: this.fb.control(''),
    segment: this.fb.control(''),
    instrumentType: this.fb.control(''),
    symbol: this.fb.control(''),
    watchlist: this.fb.control(''),
    scannerSource: this.fb.control(''),
    tradingSession: this.fb.control(''),
    allowedDaysCsv: this.fb.control(''),
    marketContext: this.fb.control(''),
    underlyingType: this.fb.control(''),
    underlying: this.fb.control(''),
    tradingInstrument: this.fb.control(''),
    optionDirection: this.fb.control(''),
    strikeSelection: this.fb.control(''),
    strikeCustomOffset: this.fb.control<number | null>(null),
    expirySelection: this.fb.control(''),
    expiryCustomDate: this.fb.control(''),
  });

  // Drive conditional field visibility — form.valueChanges isn't itself a signal, and
  // form.reset({emitEvent:false}) deliberately doesn't fire it, so these are kept in sync
  // from both the reset effect below AND the valueChanges subscription, not just one.
  protected readonly underlyingTypeValue = signal('');
  protected readonly tradingInstrumentValue = signal('');
  protected readonly strikeSelectionValue = signal('');
  protected readonly expirySelectionValue = signal('');

  protected readonly showOptionsFields = () => this.tradingInstrumentValue() === 'OPTIONS';
  protected readonly showEquityPlaceholder = () => this.underlyingTypeValue() === 'EQUITY';
  protected readonly showCustomOffset = () => this.strikeSelectionValue() === 'CUSTOM_OFFSET';
  protected readonly showCustomExpiry = () => this.expirySelectionValue() === 'CUSTOM';

  constructor() {
    effect(() => {
      const value = toFormValue(this.selection());
      this.form.reset(value, { emitEvent: false });
      this.syncDisplaySignals(value);
    });
    this.form.valueChanges.subscribe(() => {
      const value = this.form.getRawValue();
      this.syncDisplaySignals(value);
      this.changed.emit(fromFormValue(value));
    });
  }

  private syncDisplaySignals(value: MarketSelectionFormValue): void {
    this.underlyingTypeValue.set(value.underlyingType);
    this.tradingInstrumentValue.set(value.tradingInstrument);
    this.strikeSelectionValue.set(value.strikeSelection);
    this.expirySelectionValue.set(value.expirySelection);
  }
}
