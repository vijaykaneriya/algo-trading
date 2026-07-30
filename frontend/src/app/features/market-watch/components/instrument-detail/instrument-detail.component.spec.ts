import { TestBed } from '@angular/core/testing';
import { InstrumentDetailComponent } from '@features/market-watch/components/instrument-detail/instrument-detail.component';
import { buildInstrument } from '@features/market-watch/testing/instrument.testing';

function setup() {
  TestBed.configureTestingModule({ imports: [InstrumentDetailComponent] });
  return TestBed.createComponent(InstrumentDetailComponent);
}

describe('InstrumentDetailComponent', () => {
  it('shows an empty state when no instrument is selected', () => {
    const fixture = setup();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-card')).toBeFalsy();
  });

  it('renders the symbol, exchange, and status once an instrument is selected', () => {
    const fixture = setup();
    fixture.componentRef.setInput('instrument', buildInstrument({ tradingSymbol: 'NIFTY-CE', exchange: 'NSE_FO', status: 'active' }));
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent;
    expect(text).toContain('NIFTY-CE');
    expect(text).toContain('NSE_FO');
    expect(text).toContain('Active');
  });

  it('emits favoriteToggled when the favorite button is clicked', () => {
    const fixture = setup();
    fixture.componentRef.setInput('instrument', buildInstrument());
    fixture.detectChanges();

    let toggled = false;
    fixture.componentInstance.favoriteToggled.subscribe(() => (toggled = true));
    fixture.nativeElement.querySelector('app-favorite-button button').click();
    expect(toggled).toBe(true);
  });

  it('shows "Add to <watchlist>" when not in the active watchlist, and emits addToWatchlist on click', () => {
    const fixture = setup();
    fixture.componentRef.setInput('instrument', buildInstrument());
    fixture.componentRef.setInput('inActiveWatchlist', false);
    fixture.componentRef.setInput('activeWatchlistName', 'My Watchlist');
    fixture.detectChanges();

    const button: HTMLElement = fixture.nativeElement.querySelector('app-button button');
    expect(button.textContent).toContain('Add to My Watchlist');

    let added = false;
    fixture.componentInstance.addToWatchlist.subscribe(() => (added = true));
    button.click();
    expect(added).toBe(true);
  });

  it('shows "Remove from <watchlist>" when already in the active watchlist, and emits removeFromWatchlist on click', () => {
    const fixture = setup();
    fixture.componentRef.setInput('instrument', buildInstrument());
    fixture.componentRef.setInput('inActiveWatchlist', true);
    fixture.componentRef.setInput('activeWatchlistName', 'My Watchlist');
    fixture.detectChanges();

    const button: HTMLElement = fixture.nativeElement.querySelector('app-button button');
    expect(button.textContent).toContain('Remove from My Watchlist');

    let removed = false;
    fixture.componentInstance.removeFromWatchlist.subscribe(() => (removed = true));
    button.click();
    expect(removed).toBe(true);
  });

  it('shows market depth and chart placeholders, never fabricated data', () => {
    const fixture = setup();
    fixture.componentRef.setInput('instrument', buildInstrument());
    fixture.detectChanges();

    const emptyStates = fixture.nativeElement.querySelectorAll('app-empty-state');
    expect(emptyStates.length).toBe(2); // market depth + chart
  });

  it('shows "—" for instrument-info fields the instrument does not have (strike, option type, expiry)', () => {
    const fixture = setup();
    fixture.componentRef.setInput('instrument', buildInstrument({ optionType: null, strike: null, expiry: null }));
    fixture.detectChanges();

    const dds = Array.from(fixture.nativeElement.querySelectorAll('dd') as NodeListOf<HTMLElement>).map((d) => d.textContent?.trim());
    expect(dds.filter((v) => v === '—').length).toBe(3);
  });
});
