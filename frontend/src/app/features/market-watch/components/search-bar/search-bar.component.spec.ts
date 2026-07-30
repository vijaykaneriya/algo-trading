import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { SearchBarComponent } from '@features/market-watch/components/search-bar/search-bar.component';
import type { MarketWatchSearchFilters } from '@features/market-watch/components/search-bar/search-bar.component';
import { buildInstrument } from '@features/market-watch/testing/instrument.testing';

const INSTRUMENTS = [
  buildInstrument({ key: '1', tradingSymbol: 'NIFTY-CE', exchange: 'NSE_FO', optionType: 'CE' }),
  buildInstrument({ key: '2', tradingSymbol: 'NIFTY-PE', exchange: 'NSE_FO', optionType: 'PE' }),
  buildInstrument({ key: '3', tradingSymbol: 'BANKNIFTY-CE', exchange: 'BSE_FO', optionType: 'CE' }),
];

function setup() {
  TestBed.configureTestingModule({ imports: [SearchBarComponent] });
  const fixture = TestBed.createComponent(SearchBarComponent);
  fixture.componentRef.setInput('instruments', INSTRUMENTS);
  fixture.detectChanges();
  return fixture;
}

function typeInto(fixture: ReturnType<typeof setup>, value: string): void {
  const input: HTMLInputElement = fixture.nativeElement.querySelector('input[type="search"]');
  input.value = value;
  input.dispatchEvent(new Event('input'));
}

describe('SearchBarComponent', () => {
  it('debounces text input before emitting filtersChanged', fakeAsync(() => {
    const fixture = setup();
    const emitted: MarketWatchSearchFilters[] = [];
    fixture.componentInstance.filtersChanged.subscribe((f: MarketWatchSearchFilters) => emitted.push(f));

    typeInto(fixture, 'nif');
    expect(emitted.length).toBe(0); // not yet — still debouncing

    tick(250);
    expect(emitted.length).toBe(1);
    expect(emitted[0]).toEqual({ query: 'nif', exchange: null, optionType: null });
  }));

  it('rapid keystrokes within the debounce window only emit once, with the final value', fakeAsync(() => {
    const fixture = setup();
    const emitted: MarketWatchSearchFilters[] = [];
    fixture.componentInstance.filtersChanged.subscribe((f: MarketWatchSearchFilters) => emitted.push(f));

    typeInto(fixture, 'n');
    tick(100);
    typeInto(fixture, 'ni');
    tick(100);
    typeInto(fixture, 'nif');
    tick(250);

    expect(emitted.length).toBe(1);
    expect(emitted[0].query).toBe('nif');
  }));

  it('changing the exchange filter emits immediately, without waiting for debounce', () => {
    const fixture = setup();
    const emitted: MarketWatchSearchFilters[] = [];
    fixture.componentInstance.filtersChanged.subscribe((f: MarketWatchSearchFilters) => emitted.push(f));

    const select: HTMLSelectElement = fixture.nativeElement.querySelectorAll('select')[0];
    select.value = 'NSE_FO';
    select.dispatchEvent(new Event('change'));

    expect(emitted.length).toBe(1);
    expect(emitted[0]).toEqual({ query: '', exchange: 'NSE_FO', optionType: null });
  });

  it('changing the instrument-type filter emits immediately', () => {
    const fixture = setup();
    const emitted: MarketWatchSearchFilters[] = [];
    fixture.componentInstance.filtersChanged.subscribe((f: MarketWatchSearchFilters) => emitted.push(f));

    const select: HTMLSelectElement = fixture.nativeElement.querySelectorAll('select')[1];
    select.value = 'CE';
    select.dispatchEvent(new Event('change'));

    expect(emitted[0]).toEqual({ query: '', exchange: null, optionType: 'CE' });
  });

  it('shows suggestions matching the typed query (substring, case-insensitive), derived from the instruments input', fakeAsync(() => {
    const fixture = setup();
    typeInto(fixture, 'nifty');
    tick(250);
    fixture.detectChanges();

    // 'BANKNIFTY-CE' also matches — it contains 'nifty' as a substring.
    const suggestions = Array.from(fixture.nativeElement.querySelectorAll('.list-group-item') as NodeListOf<HTMLElement>).map((el) =>
      el.textContent?.trim(),
    );
    expect(suggestions).toEqual(['NIFTY-CE', 'NIFTY-PE', 'BANKNIFTY-CE']);
  }));

  it('only suggests the one instrument that uniquely matches a more specific query', fakeAsync(() => {
    const fixture = setup();
    typeInto(fixture, 'banknifty');
    tick(250);
    fixture.detectChanges();

    const suggestions = Array.from(fixture.nativeElement.querySelectorAll('.list-group-item') as NodeListOf<HTMLElement>).map((el) =>
      el.textContent?.trim(),
    );
    expect(suggestions).toEqual(['BANKNIFTY-CE']);
  }));

  it('selecting a suggestion sets the query, records the search, and emits filters', fakeAsync(() => {
    const fixture = setup();
    const recorded: string[] = [];
    fixture.componentInstance.searchRecorded.subscribe((q: string) => recorded.push(q));

    typeInto(fixture, 'nifty');
    tick(250);
    fixture.detectChanges();

    fixture.nativeElement.querySelector('.list-group-item')?.dispatchEvent(new Event('mousedown'));
    fixture.detectChanges();

    expect(recorded).toEqual(['NIFTY-CE']);
  }));

  it('clear() resets query and both filters and emits the reset state', () => {
    const fixture = setup();
    const emitted: MarketWatchSearchFilters[] = [];
    fixture.componentInstance.filtersChanged.subscribe((f: MarketWatchSearchFilters) => emitted.push(f));

    typeInto(fixture, 'nifty');
    fixture.componentInstance['clear']();

    expect(emitted[emitted.length - 1]).toEqual({ query: '', exchange: null, optionType: null });
  });

  it('exchange options are derived as the distinct, sorted set of exchanges from the instruments input', () => {
    const fixture = setup();
    fixture.detectChanges();
    const options = Array.from(fixture.nativeElement.querySelectorAll('select')[0].querySelectorAll('option') as NodeListOf<HTMLOptionElement>).map(
      (o) => o.value,
    );
    expect(options).toEqual(['', 'BSE_FO', 'NSE_FO']);
  });

  it('clicking a recent search selects it immediately', () => {
    TestBed.configureTestingModule({ imports: [SearchBarComponent] });
    const fixture = TestBed.createComponent(SearchBarComponent);
    fixture.componentRef.setInput('instruments', INSTRUMENTS);
    fixture.componentRef.setInput('recentSearches', ['banknifty']);
    fixture.detectChanges();

    const emitted: MarketWatchSearchFilters[] = [];
    fixture.componentInstance.filtersChanged.subscribe((f: MarketWatchSearchFilters) => emitted.push(f));

    const recentButtons = fixture.nativeElement.querySelectorAll('.btn-outline-secondary');
    (recentButtons[recentButtons.length - 1] as HTMLButtonElement).click();

    expect(emitted[0].query).toBe('banknifty');
  });
});
