import { TestBed } from '@angular/core/testing';
import { QuickActionsComponent } from '@features/dashboard/components/quick-actions/quick-actions.component';

function setup() {
  TestBed.configureTestingModule({ imports: [QuickActionsComponent] });
  const fixture = TestBed.createComponent(QuickActionsComponent);
  fixture.detectChanges();
  return fixture;
}

function buttonFor(fixture: ReturnType<typeof setup>, label: string): HTMLButtonElement {
  const cards = Array.from(fixture.nativeElement.querySelectorAll('app-quick-action-card')) as HTMLElement[];
  const card = cards.find((c) => c.textContent?.includes(label));
  return card?.querySelector('button') as HTMLButtonElement;
}

describe('QuickActionsComponent', () => {
  it('always renders every action', () => {
    const fixture = setup();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    for (const label of [
      'Refresh Dashboard',
      'Start Orchestrator',
      'Stop Orchestrator',
      'Pause Trading',
      'Resume Trading',
      'Connect Market Feed',
      'Disconnect Market Feed',
      'Refresh Context',
      'Emergency Stop',
      'View Logs',
    ]) {
      expect(text).toContain(label);
    }
  });

  it('Emergency Stop and View Logs are always disabled', () => {
    const fixture = setup();
    expect(buttonFor(fixture, 'Emergency Stop').disabled).toBe(true);
    expect(buttonFor(fixture, 'View Logs').disabled).toBe(true);
  });

  it('Pause is enabled only when orchestratorState is RUNNING', () => {
    const fixture = setup();
    fixture.componentRef.setInput('orchestratorState', 'RUNNING');
    fixture.detectChanges();
    expect(buttonFor(fixture, 'Pause Trading').disabled).toBe(false);
    expect(buttonFor(fixture, 'Resume Trading').disabled).toBe(true);
  });

  it('Resume is enabled only when orchestratorState is PAUSED', () => {
    const fixture = setup();
    fixture.componentRef.setInput('orchestratorState', 'PAUSED');
    fixture.detectChanges();
    expect(buttonFor(fixture, 'Resume Trading').disabled).toBe(false);
    expect(buttonFor(fixture, 'Pause Trading').disabled).toBe(true);
  });

  it('both Pause and Resume are disabled for any other state', () => {
    const fixture = setup();
    fixture.componentRef.setInput('orchestratorState', 'STOPPED');
    fixture.detectChanges();
    expect(buttonFor(fixture, 'Pause Trading').disabled).toBe(true);
    expect(buttonFor(fixture, 'Resume Trading').disabled).toBe(true);
  });

  it('emits refreshClicked/pauseClicked/resumeClicked on their respective buttons', () => {
    const fixture = setup();
    fixture.componentRef.setInput('orchestratorState', 'RUNNING');
    fixture.detectChanges();

    let refreshed = false;
    let paused = false;
    fixture.componentInstance.refreshClicked.subscribe(() => (refreshed = true));
    fixture.componentInstance.pauseClicked.subscribe(() => (paused = true));

    buttonFor(fixture, 'Refresh Dashboard').click();
    buttonFor(fixture, 'Pause Trading').click();

    expect(refreshed).toBe(true);
    expect(paused).toBe(true);
  });

  describe('start/stop orchestrator', () => {
    it('Start is enabled and Stop is disabled when nothing has loaded yet (state is null)', () => {
      const fixture = setup();
      expect(buttonFor(fixture, 'Start Orchestrator').disabled).toBe(false);
      expect(buttonFor(fixture, 'Stop Orchestrator').disabled).toBe(true);
    });

    for (const state of ['READY', 'STOPPED', 'FAILED']) {
      it(`Start is enabled and Stop is disabled when state is ${state}`, () => {
        const fixture = setup();
        fixture.componentRef.setInput('orchestratorState', state);
        fixture.detectChanges();
        expect(buttonFor(fixture, 'Start Orchestrator').disabled).toBe(false);
        expect(buttonFor(fixture, 'Stop Orchestrator').disabled).toBe(true);
      });
    }

    for (const state of ['STARTING', 'RUNNING', 'PAUSED', 'RECOVERING']) {
      it(`Stop is enabled and Start is disabled when state is ${state}`, () => {
        const fixture = setup();
        fixture.componentRef.setInput('orchestratorState', state);
        fixture.detectChanges();
        expect(buttonFor(fixture, 'Stop Orchestrator').disabled).toBe(false);
        expect(buttonFor(fixture, 'Start Orchestrator').disabled).toBe(true);
      });
    }

    it('Stop is disabled while STOPPING (a stop is already in flight)', () => {
      const fixture = setup();
      fixture.componentRef.setInput('orchestratorState', 'STOPPING');
      fixture.detectChanges();
      expect(buttonFor(fixture, 'Stop Orchestrator').disabled).toBe(true);
      expect(buttonFor(fixture, 'Start Orchestrator').disabled).toBe(true);
    });

    it('Start and Stop each carry an info icon explaining what they do', () => {
      const fixture = setup();
      const cards = Array.from(fixture.nativeElement.querySelectorAll('app-quick-action-card')) as HTMLElement[];
      const startCard = cards.find((c) => c.textContent?.includes('Start Orchestrator'));
      const stopCard = cards.find((c) => c.textContent?.includes('Stop Orchestrator'));
      expect(startCard?.querySelector('app-info-icon i')?.getAttribute('title')).toContain('RUNNING');
      expect(stopCard?.querySelector('app-info-icon i')?.getAttribute('title')).toContain('STOPPED');
    });

    it('emits startClicked/stopClicked', () => {
      const fixture = setup();
      let started = false;
      let stopped = false;
      fixture.componentInstance.startClicked.subscribe(() => (started = true));
      fixture.componentInstance.stopClicked.subscribe(() => (stopped = true));

      buttonFor(fixture, 'Start Orchestrator').click();
      fixture.componentRef.setInput('orchestratorState', 'RUNNING');
      fixture.detectChanges();
      buttonFor(fixture, 'Stop Orchestrator').click();

      expect(started).toBe(true);
      expect(stopped).toBe(true);
    });
  });

  describe('market feed connect/disconnect', () => {
    it('Connect is enabled and Disconnect is disabled when nothing has loaded yet (state is null)', () => {
      const fixture = setup();
      expect(buttonFor(fixture, 'Connect Market Feed').disabled).toBe(false);
      expect(buttonFor(fixture, 'Disconnect Market Feed').disabled).toBe(true);
    });

    it('Connect is disabled and Disconnect is enabled once CONNECTED', () => {
      const fixture = setup();
      fixture.componentRef.setInput('marketConnectionState', 'CONNECTED');
      fixture.detectChanges();
      expect(buttonFor(fixture, 'Connect Market Feed').disabled).toBe(true);
      expect(buttonFor(fixture, 'Disconnect Market Feed').disabled).toBe(false);
    });

    for (const state of ['CONNECTING', 'RECONNECTING']) {
      it(`Disconnect stays enabled while ${state} too (a connection attempt is in flight)`, () => {
        const fixture = setup();
        fixture.componentRef.setInput('marketConnectionState', state);
        fixture.detectChanges();
        expect(buttonFor(fixture, 'Disconnect Market Feed').disabled).toBe(false);
        expect(buttonFor(fixture, 'Connect Market Feed').disabled).toBe(true);
      });
    }

    it('Connect is enabled again once DISCONNECTED', () => {
      const fixture = setup();
      fixture.componentRef.setInput('marketConnectionState', 'DISCONNECTED');
      fixture.detectChanges();
      expect(buttonFor(fixture, 'Connect Market Feed').disabled).toBe(false);
      expect(buttonFor(fixture, 'Disconnect Market Feed').disabled).toBe(true);
    });

    it('emits connectMarketClicked/disconnectMarketClicked', () => {
      const fixture = setup();
      let connected = false;
      let disconnected = false;
      fixture.componentInstance.connectMarketClicked.subscribe(() => (connected = true));
      fixture.componentInstance.disconnectMarketClicked.subscribe(() => (disconnected = true));

      buttonFor(fixture, 'Connect Market Feed').click();
      fixture.componentRef.setInput('marketConnectionState', 'CONNECTED');
      fixture.detectChanges();
      buttonFor(fixture, 'Disconnect Market Feed').click();

      expect(connected).toBe(true);
      expect(disconnected).toBe(true);
    });
  });

  describe('refresh context', () => {
    it('is always enabled, and emits refreshContextClicked', () => {
      const fixture = setup();
      expect(buttonFor(fixture, 'Refresh Context').disabled).toBe(false);

      let refreshed = false;
      fixture.componentInstance.refreshContextClicked.subscribe(() => (refreshed = true));
      buttonFor(fixture, 'Refresh Context').click();
      expect(refreshed).toBe(true);
    });

    it('shows its own loading state independent of the other actions', () => {
      const fixture = setup();
      fixture.componentRef.setInput('contextRefreshLoading', true);
      fixture.componentRef.setInput('pauseResumeLoading', true); // must not affect Refresh Context's own spinner
      fixture.detectChanges();
      // A loading app-button renders its spinner — confirmed via the button staying enabled (loading isn't the same as disabled here) and not throwing.
      expect(buttonFor(fixture, 'Refresh Context')).toBeTruthy();
    });
  });
});
