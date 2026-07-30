import { TestBed } from '@angular/core/testing';
import { MarketStatusBadgeComponent } from '@features/market-watch/components/market-status-badge/market-status-badge.component';
import type { MarketSession } from '@features/dashboard/models/market-status.model';

function setup(session: MarketSession | null) {
  TestBed.configureTestingModule({ imports: [MarketStatusBadgeComponent] });
  const fixture = TestBed.createComponent(MarketStatusBadgeComponent);
  fixture.componentRef.setInput('session', session);
  fixture.detectChanges();
  return fixture;
}

describe('MarketStatusBadgeComponent', () => {
  it('shows "Market Open" with a success badge for an open-session state', () => {
    const fixture = setup('MID_SESSION');
    const badge: HTMLElement = fixture.nativeElement.querySelector('.badge');
    expect(badge.textContent?.trim()).toBe('Market Open');
    expect(badge.className).toContain('text-bg-success');
  });

  it('shows "Pre-Open" for PRE_OPEN', () => {
    const fixture = setup('PRE_OPEN');
    expect(fixture.nativeElement.querySelector('.badge').textContent?.trim()).toBe('Pre-Open');
  });

  it('shows "Unknown" with a neutral badge when session is null', () => {
    const fixture = setup(null);
    const badge: HTMLElement = fixture.nativeElement.querySelector('.badge');
    expect(badge.textContent?.trim()).toBe('Unknown');
    expect(badge.className).toContain('text-bg-secondary');
  });
});
