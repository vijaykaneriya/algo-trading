import { TestBed } from '@angular/core/testing';
import { PriceChangeBadgeComponent } from '@features/market-watch/components/price-change-badge/price-change-badge.component';

function setup(change: number | null, changePercent: number | null) {
  TestBed.configureTestingModule({ imports: [PriceChangeBadgeComponent] });
  const fixture = TestBed.createComponent(PriceChangeBadgeComponent);
  fixture.componentRef.setInput('change', change);
  fixture.componentRef.setInput('changePercent', changePercent);
  fixture.detectChanges();
  return fixture;
}

describe('PriceChangeBadgeComponent', () => {
  it('renders a success badge for a positive change', () => {
    const fixture = setup(5.5, 2.1);
    const badge: HTMLElement = fixture.nativeElement.querySelector('.badge');
    expect(badge.className).toContain('text-bg-success');
    expect(badge.textContent).toContain('2.10%');
  });

  it('renders a danger badge for a negative change', () => {
    const fixture = setup(-5.5, -2.1);
    expect(fixture.nativeElement.querySelector('.badge').className).toContain('text-bg-danger');
  });

  it('renders a neutral badge and "—" when change data is unavailable', () => {
    const fixture = setup(null, null);
    const badge: HTMLElement = fixture.nativeElement.querySelector('.badge');
    expect(badge.className).toContain('text-bg-secondary');
    expect(badge.textContent).toContain('—');
  });
});
