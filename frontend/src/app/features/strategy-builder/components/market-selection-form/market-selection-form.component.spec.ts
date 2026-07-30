import { TestBed } from '@angular/core/testing';

import { MarketSelectionFormComponent } from '@features/strategy-builder/components/market-selection-form/market-selection-form.component';
import type { MarketSelection } from '@features/strategy-builder/models/strategy-definition.model';

const SELECTION: MarketSelection = {
  exchange: 'NSE',
  segment: null,
  instrumentType: null,
  symbol: null,
  watchlist: null,
  scannerSource: null,
  tradingSession: null,
  allowedDays: ['MON', 'TUE'],
  marketContext: null,
  underlyingType: null,
  underlying: null,
  tradingInstrument: null,
  optionDirection: null,
  strikeSelection: null,
  strikeCustomOffset: null,
  expirySelection: null,
  expiryCustomDate: null,
};

function setup(selection = SELECTION) {
  TestBed.configureTestingModule({ imports: [MarketSelectionFormComponent] });
  const fixture = TestBed.createComponent(MarketSelectionFormComponent);
  fixture.componentRef.setInput('selection', selection);
  fixture.detectChanges();
  return fixture;
}

describe('MarketSelectionFormComponent', () => {
  it('populates the form from the input selection', () => {
    const fixture = setup();
    expect((fixture.nativeElement.querySelector('#market-exchange') as HTMLSelectElement).value).toBe('NSE');
    expect((fixture.nativeElement.querySelector('#market-allowed-days') as HTMLInputElement).value).toBe('MON, TUE');
  });

  it('emits changed with allowedDays parsed and uppercased', () => {
    const fixture = setup();
    let emitted: MarketSelection | undefined;
    fixture.componentInstance.changed.subscribe((v) => (emitted = v));

    const daysInput = fixture.nativeElement.querySelector('#market-allowed-days') as HTMLInputElement;
    daysInput.value = 'wed, thu';
    daysInput.dispatchEvent(new Event('input'));

    expect(emitted?.allowedDays).toEqual(['WED', 'THU']);
  });

  it('maps a blank text field back to null, not an empty string', () => {
    const fixture = setup();
    let emitted: MarketSelection | undefined;
    fixture.componentInstance.changed.subscribe((v) => (emitted = v));

    const watchlistInput = fixture.nativeElement.querySelector('#market-watchlist') as HTMLInputElement;
    watchlistInput.value = '  ';
    watchlistInput.dispatchEvent(new Event('input'));

    expect(emitted?.watchlist).toBeNull();
  });

  it('renders symbol as read-only, never editable', () => {
    const fixture = setup();
    const symbolInput = fixture.nativeElement.querySelector('#market-symbol') as HTMLInputElement;
    expect(symbolInput.readOnly).toBe(true);
  });

  it('hides Options-only fields until Trading Instrument is OPTIONS', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('#market-option-direction')).toBeNull();
    expect(fixture.nativeElement.querySelector('#market-strike-selection')).toBeNull();
    expect(fixture.nativeElement.querySelector('#market-expiry-selection')).toBeNull();

    const tradingInstrumentSelect = fixture.nativeElement.querySelector('#market-trading-instrument') as HTMLSelectElement;
    tradingInstrumentSelect.value = 'OPTIONS';
    tradingInstrumentSelect.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('#market-option-direction')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('#market-strike-selection')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('#market-expiry-selection')).not.toBeNull();
  });

  it('shows Custom Offset only when Strike Selection is CUSTOM_OFFSET', () => {
    const fixture = setup({ ...SELECTION, tradingInstrument: 'OPTIONS' });
    expect(fixture.nativeElement.querySelector('#market-strike-custom-offset')).toBeNull();

    const strikeSelect = fixture.nativeElement.querySelector('#market-strike-selection') as HTMLSelectElement;
    strikeSelect.value = 'CUSTOM_OFFSET';
    strikeSelect.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('#market-strike-custom-offset')).not.toBeNull();
  });

  it('shows Custom Expiry Date only when Expiry Selection is CUSTOM', () => {
    const fixture = setup({ ...SELECTION, tradingInstrument: 'OPTIONS' });
    expect(fixture.nativeElement.querySelector('#market-expiry-custom-date')).toBeNull();

    const expirySelect = fixture.nativeElement.querySelector('#market-expiry-selection') as HTMLSelectElement;
    expirySelect.value = 'CUSTOM';
    expirySelect.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('#market-expiry-custom-date')).not.toBeNull();
  });

  it('shows the Equity placeholder instead of the underlying dropdown when Underlying Type is EQUITY', () => {
    const fixture = setup();
    const underlyingTypeSelect = fixture.nativeElement.querySelector('#market-underlying-type') as HTMLSelectElement;
    underlyingTypeSelect.value = 'EQUITY';
    underlyingTypeSelect.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    const underlyingSelect = fixture.nativeElement.querySelector('#market-underlying') as HTMLSelectElement;
    expect(underlyingSelect.disabled).toBe(true);
  });

  it('populates the Underlying dropdown from the underlyings input, no hardcoded list', () => {
    TestBed.configureTestingModule({ imports: [MarketSelectionFormComponent] });
    const fixture = TestBed.createComponent(MarketSelectionFormComponent);
    fixture.componentRef.setInput('selection', SELECTION);
    fixture.componentRef.setInput('underlyings', [
      { code: 'NIFTY_50', displayName: 'NIFTY 50' },
      { code: 'BANKNIFTY', displayName: 'BANK NIFTY' },
    ]);
    fixture.detectChanges();

    const options = fixture.nativeElement.querySelectorAll('#market-underlying option');
    const labels = Array.from(options as NodeListOf<HTMLOptionElement>).map((o) => o.textContent?.trim());
    expect(labels).toContain('NIFTY 50');
    expect(labels).toContain('BANK NIFTY');
  });

  it('emits strikeCustomOffset as a number, not a string', () => {
    const fixture = setup({ ...SELECTION, tradingInstrument: 'OPTIONS', strikeSelection: 'CUSTOM_OFFSET' });
    fixture.detectChanges();
    let emitted: MarketSelection | undefined;
    fixture.componentInstance.changed.subscribe((v) => (emitted = v));

    const offsetInput = fixture.nativeElement.querySelector('#market-strike-custom-offset') as HTMLInputElement;
    offsetInput.value = '3';
    offsetInput.dispatchEvent(new Event('input'));

    expect(emitted?.strikeCustomOffset).toBe(3);
  });
});
