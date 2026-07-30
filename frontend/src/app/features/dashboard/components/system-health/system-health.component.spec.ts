import { TestBed } from '@angular/core/testing';
import { SystemHealthComponent } from '@features/dashboard/components/system-health/system-health.component';
import type { OrchestratorHealth } from '@features/dashboard/models/orchestrator.model';

function setup() {
  TestBed.configureTestingModule({ imports: [SystemHealthComponent] });
  const fixture = TestBed.createComponent(SystemHealthComponent);
  fixture.detectChanges();
  return fixture;
}

const HEALTHY: OrchestratorHealth = {
  healthy: true,
  broker_connected: true,
  market_data_connected: true,
  database_healthy: true,
  monitors: { instrument: true, scanner: true, context: true, order: true, trade: true, decision: true },
  checked_at: '',
};

describe('SystemHealthComponent', () => {
  it('renders all ten health items', () => {
    const fixture = setup();
    fixture.componentRef.setInput('health', HEALTHY);
    fixture.detectChanges();
    const cards = fixture.nativeElement.querySelectorAll('app-health-card');
    expect(cards.length).toBe(10);
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    for (const label of ['Backend API', 'Database', 'Broker', 'Market Feed', 'Trading Orchestrator', 'Scanner', 'Strategy Engine', 'Risk Engine', 'Order Engine', 'Trade Engine']) {
      expect(text).toContain(label);
    }
  });

  it('shows Risk Engine as Unknown — no backend signal exists for it', () => {
    const fixture = setup();
    fixture.componentRef.setInput('health', HEALTHY);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Unknown');
  });

  it('shows Backend API as Offline when backendReachable=false, regardless of health data', () => {
    const fixture = setup();
    fixture.componentRef.setInput('health', HEALTHY);
    fixture.componentRef.setInput('backendReachable', false);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Offline');
  });

  it('shows Disconnected for Broker/Market Feed when their booleans are false', () => {
    const fixture = setup();
    fixture.componentRef.setInput('health', { ...HEALTHY, broker_connected: false, market_data_connected: false });
    fixture.detectChanges();
    const disconnectedCount = ((fixture.nativeElement as HTMLElement).textContent ?? '').match(/Disconnected/g)?.length ?? 0;
    expect(disconnectedCount).toBe(2);
  });

  it('gives every one of the ten items its own info icon', () => {
    const fixture = setup();
    fixture.componentRef.setInput('health', HEALTHY);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelectorAll('app-info-icon').length).toBe(10);
  });

  it('handles a null health input gracefully (no data loaded yet)', () => {
    const fixture = setup();
    expect(() => fixture.detectChanges()).not.toThrow();
    expect(fixture.nativeElement.querySelectorAll('app-health-card').length).toBe(10);
  });
});
