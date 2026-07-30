import { TestBed } from '@angular/core/testing';
import { QuoteCardComponent } from '@features/market-watch/components/quote-card/quote-card.component';
import { buildInstrument } from '@features/market-watch/testing/instrument.testing';
import type { Instrument } from '@features/market-watch/models/instrument.model';

function setup(overrides: Partial<Instrument> = {}) {
  TestBed.configureTestingModule({ imports: [QuoteCardComponent] });
  const fixture = TestBed.createComponent(QuoteCardComponent);
  fixture.componentRef.setInput('instrument', buildInstrument(overrides));
  fixture.detectChanges();
  return fixture;
}

describe('QuoteCardComponent', () => {
  it('renders the last price and volume/OI', () => {
    const fixture = setup();
    const text = fixture.nativeElement.textContent;
    expect(text).toContain('1000');
    expect(text).toContain('500');
  });

  it('shows "—" for OHLC fields the backend does not provide, never a fabricated value', () => {
    const fixture = setup();
    const rows = fixture.nativeElement.querySelectorAll('.row > div > div:last-child');
    const values = Array.from(rows as NodeListOf<HTMLElement>).map((el) => el.textContent?.trim());
    // open/high/low/close/prevClose all null -> CurrencyCompactPipe renders '—'
    expect(values.filter((v) => v === '—').length).toBeGreaterThanOrEqual(5);
  });
});
