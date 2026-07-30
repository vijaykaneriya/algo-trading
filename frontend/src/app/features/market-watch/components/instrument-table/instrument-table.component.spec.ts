import { TestBed } from '@angular/core/testing';
import { InstrumentTableComponent } from '@features/market-watch/components/instrument-table/instrument-table.component';
import { buildInstrument } from '@features/market-watch/testing/instrument.testing';
import type { Instrument } from '@features/market-watch/models/instrument.model';

const INSTRUMENTS: Instrument[] = [
  buildInstrument({ key: '1', tradingSymbol: 'BANKNIFTY-CE', exchange: 'NSE_FO', lastPrice: 300, volume: 5000 }),
  buildInstrument({ key: '2', tradingSymbol: 'NIFTY-CE', exchange: 'NSE_FO', lastPrice: 150, volume: 1000 }),
  buildInstrument({ key: '3', tradingSymbol: 'NIFTY-PE', exchange: 'BSE_FO', lastPrice: 100, volume: 9000 }),
];

function setup() {
  TestBed.configureTestingModule({ imports: [InstrumentTableComponent] });
  const fixture = TestBed.createComponent(InstrumentTableComponent);
  fixture.componentRef.setInput('instruments', INSTRUMENTS);
  fixture.detectChanges();
  return fixture;
}

function symbolCells(fixture: ReturnType<typeof setup>): string[] {
  return Array.from(fixture.nativeElement.querySelectorAll('tbody tr td:nth-child(2)') as NodeListOf<HTMLElement>).map((td) =>
    td.textContent?.trim(),
  ) as string[];
}

describe('InstrumentTableComponent', () => {
  it('renders one row per instrument, sorted by symbol ascending by default', () => {
    const fixture = setup();
    expect(symbolCells(fixture)).toEqual(['BANKNIFTY-CE', 'NIFTY-CE', 'NIFTY-PE']);
  });

  it('clicking a sortable column header re-sorts; clicking it again reverses direction', () => {
    const fixture = setup();
    const ltpHeader: HTMLElement = fixture.nativeElement.querySelectorAll('th')[3]; // Symbol, Exchange, then LTP
    ltpHeader.click();
    fixture.detectChanges();
    expect(symbolCells(fixture)).toEqual(['NIFTY-PE', 'NIFTY-CE', 'BANKNIFTY-CE']); // ascending by lastPrice: 100, 150, 300

    ltpHeader.click();
    fixture.detectChanges();
    expect(symbolCells(fixture)).toEqual(['BANKNIFTY-CE', 'NIFTY-CE', 'NIFTY-PE']); // descending
  });

  it('emits rowSelected with the instrument key when a row is clicked', () => {
    const fixture = setup();
    let selected: string | undefined;
    fixture.componentInstance.rowSelected.subscribe((key: string) => (selected = key));

    fixture.nativeElement.querySelector('tbody tr').click();
    expect(selected).toBe('1');
  });

  it('emits favoriteToggled with the instrument key, without also triggering rowSelected', () => {
    const fixture = setup();
    let selected: string | undefined;
    let toggled: string | undefined;
    fixture.componentInstance.rowSelected.subscribe((key: string) => (selected = key));
    fixture.componentInstance.favoriteToggled.subscribe((key: string) => (toggled = key));

    fixture.nativeElement.querySelector('tbody tr button').click();
    expect(toggled).toBe('1');
    expect(selected).toBeUndefined();
  });

  it('shows a skeleton while loading', () => {
    TestBed.configureTestingModule({ imports: [InstrumentTableComponent] });
    const fixture = TestBed.createComponent(InstrumentTableComponent);
    fixture.componentRef.setInput('loading', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-skeleton-loader')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('table')).toBeFalsy();
  });

  it('shows an error state with a working retry when failed', () => {
    TestBed.configureTestingModule({ imports: [InstrumentTableComponent] });
    const fixture = TestBed.createComponent(InstrumentTableComponent);
    fixture.componentRef.setInput('failed', true);
    fixture.detectChanges();

    let retried = false;
    fixture.componentInstance.retry.subscribe(() => (retried = true));
    fixture.nativeElement.querySelector('button')?.click();
    expect(retried).toBe(true);
  });

  it('shows an empty state when there are no instruments', () => {
    TestBed.configureTestingModule({ imports: [InstrumentTableComponent] });
    const fixture = TestBed.createComponent(InstrumentTableComponent);
    fixture.componentRef.setInput('instruments', []);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });
});
