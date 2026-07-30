import { TestBed } from '@angular/core/testing';
import { RefreshIndicatorComponent } from '@features/dashboard/components/refresh-indicator/refresh-indicator.component';

function setup() {
  TestBed.configureTestingModule({ imports: [RefreshIndicatorComponent] });
  const fixture = TestBed.createComponent(RefreshIndicatorComponent);
  fixture.detectChanges();
  return fixture;
}

describe('RefreshIndicatorComponent', () => {
  it('shows "Refreshing…" while loading, regardless of lastRefreshedAt', () => {
    const fixture = setup();
    fixture.componentRef.setInput('loading', true);
    fixture.componentRef.setInput('lastRefreshedAt', new Date());
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Refreshing');
  });

  it('shows "Updated ..." when not loading and a last-refresh time exists', () => {
    const fixture = setup();
    fixture.componentRef.setInput('loading', false);
    fixture.componentRef.setInput('lastRefreshedAt', new Date());
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Updated');
  });

  it('shows "Not yet loaded" when neither loading nor ever refreshed', () => {
    const fixture = setup();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Not yet loaded');
  });
});
