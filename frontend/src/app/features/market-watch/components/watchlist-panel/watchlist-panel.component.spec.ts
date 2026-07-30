import { TestBed } from '@angular/core/testing';
import { WatchlistPanelComponent } from '@features/market-watch/components/watchlist-panel/watchlist-panel.component';
import { DEFAULT_WATCHLIST_ID } from '@features/market-watch/models/watchlist.model';
import type { Watchlist } from '@features/market-watch/models/watchlist.model';
import { buildInstrument } from '@features/market-watch/testing/instrument.testing';

const WATCHLISTS: Watchlist[] = [
  { id: DEFAULT_WATCHLIST_ID, name: 'My Watchlist', instrumentKeys: [], pinned: true },
  { id: 'w2', name: 'Options', instrumentKeys: ['1'], pinned: false },
];

const INSTRUMENTS = [buildInstrument({ key: '1', tradingSymbol: 'NIFTY-CE' }), buildInstrument({ key: '2', tradingSymbol: 'NIFTY-PE' })];

function setup() {
  TestBed.configureTestingModule({ imports: [WatchlistPanelComponent] });
  const fixture = TestBed.createComponent(WatchlistPanelComponent);
  fixture.componentRef.setInput('watchlists', WATCHLISTS);
  fixture.componentRef.setInput('instruments', INSTRUMENTS);
  fixture.detectChanges();
  return fixture;
}

describe('WatchlistPanelComponent', () => {
  it('renders "All Instruments" plus every watchlist, with instrument counts', () => {
    const fixture = setup();
    const items: string[] = Array.from(fixture.nativeElement.querySelectorAll('.list-group-item') as NodeListOf<HTMLElement>)
      .map((el) => el.textContent?.replace(/\s+/g, ' ').trim())
      .filter((t): t is string => !!t);
    expect(items[0]).toContain('All Instruments');
    expect(items.some((t) => t.includes('My Watchlist') && t.includes('(0)'))).toBe(true);
    expect(items.some((t) => t.includes('Options') && t.includes('(1)'))).toBe(true);
  });

  it('emits allInstrumentsSelected when the "All Instruments" row is clicked', () => {
    const fixture = setup();
    let emitted = false;
    fixture.componentInstance.allInstrumentsSelected.subscribe(() => (emitted = true));
    fixture.nativeElement.querySelectorAll('.list-group-item')[0].click();
    expect(emitted).toBe(true);
  });

  it('emits watchlistSelected with the id when a watchlist row is clicked', () => {
    const fixture = setup();
    let selected: string | undefined;
    fixture.componentInstance.watchlistSelected.subscribe((id: string) => (selected = id));
    fixture.nativeElement.querySelectorAll('.list-group-item')[2].click(); // 0=All, 1=default, 2=Options
    expect(selected).toBe('w2');
  });

  it('the default watchlist has no delete button; a custom watchlist does', () => {
    const fixture = setup();
    const rows = fixture.nativeElement.querySelectorAll('.list-group-item');
    const defaultRow: HTMLElement = rows[1];
    const customRow: HTMLElement = rows[2];
    expect(defaultRow.querySelector('[aria-label="Delete watchlist"]')).toBeFalsy();
    expect(customRow.querySelector('[aria-label="Delete watchlist"]')).toBeTruthy();
  });

  it('clicking delete emits watchlistDeleted without also selecting the watchlist', () => {
    const fixture = setup();
    let deleted: string | undefined;
    let selected: string | undefined;
    fixture.componentInstance.watchlistDeleted.subscribe((id: string) => (deleted = id));
    fixture.componentInstance.watchlistSelected.subscribe((id: string) => (selected = id));

    fixture.nativeElement.querySelector('[aria-label="Delete watchlist"]').click();
    expect(deleted).toBe('w2');
    expect(selected).toBeUndefined();
  });

  it('clicking pin emits watchlistPinToggled without also selecting the watchlist', () => {
    const fixture = setup();
    let pinned: string | undefined;
    let selected: string | undefined;
    fixture.componentInstance.watchlistPinToggled.subscribe((id: string) => (pinned = id));
    fixture.componentInstance.watchlistSelected.subscribe((id: string) => (selected = id));

    fixture.nativeElement.querySelector('[aria-label="Pin watchlist"]').click();
    expect(pinned).toBe('w2');
    expect(selected).toBeUndefined();
  });

  it('typing a name and clicking add emits watchlistCreated and clears the input', () => {
    const fixture = setup();
    let created: string | undefined;
    fixture.componentInstance.watchlistCreated.subscribe((name: string) => (created = name));

    const input: HTMLInputElement = fixture.nativeElement.querySelector('input[type="text"]');
    input.value = 'New List';
    input.dispatchEvent(new Event('input'));
    fixture.nativeElement.querySelector('.input-group button').click();
    fixture.detectChanges();

    expect(created).toBe('New List');
    // Asserts on the signal, not the raw DOM `.value` property: this test
    // set `.value` directly (bypassing Angular's binding), so Angular's
    // own dirty-check would skip re-applying '' if compared only via the
    // DOM — the signal is the actual source of truth here.
    expect(fixture.componentInstance['newWatchlistName']()).toBe('');
  });

  it('does not emit watchlistCreated for a blank name', () => {
    const fixture = setup();
    let created = false;
    fixture.componentInstance.watchlistCreated.subscribe(() => (created = true));

    const input: HTMLInputElement = fixture.nativeElement.querySelector('input[type="text"]');
    input.value = '   ';
    input.dispatchEvent(new Event('input'));
    fixture.nativeElement.querySelector('.input-group button').click();

    expect(created).toBe(false);
  });

  it('shows an empty state for favorites/recently-viewed when none are set', () => {
    const fixture = setup();
    fixture.componentRef.setInput('favoriteKeys', new Set());
    fixture.componentRef.setInput('recentlyViewed', []);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelectorAll('app-empty-state').length).toBe(2);
  });

  it('resolves favorite/recently-viewed keys to instrument symbols and emits instrumentSelected on click', () => {
    const fixture = setup();
    fixture.componentRef.setInput('favoriteKeys', new Set(['1']));
    fixture.componentRef.setInput('recentlyViewed', ['2']);
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent;
    expect(text).toContain('NIFTY-CE'); // favorite
    expect(text).toContain('NIFTY-PE'); // recently viewed

    let selected: string | undefined;
    fixture.componentInstance.instrumentSelected.subscribe((key: string) => (selected = key));
    const favoriteRow = Array.from(fixture.nativeElement.querySelectorAll('.list-group-item') as NodeListOf<HTMLElement>).find((el) =>
      el.textContent?.includes('NIFTY-CE'),
    );
    favoriteRow?.dispatchEvent(new Event('click'));
    expect(selected).toBe('1');
  });
});
