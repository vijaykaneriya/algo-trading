import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { StrategyComponent } from '@features/strategy/strategy.component';
import { StrategyTableComponent } from '@features/strategy/components/strategy-table/strategy-table.component';
import { StrategyDetailPanelComponent } from '@features/strategy/components/strategy-detail-panel/strategy-detail-panel.component';
import { StrategyCategoryListComponent } from '@features/strategy/components/strategy-category-list/strategy-category-list.component';
import { StrategyPreferencesService } from '@features/strategy/services/strategy-preferences.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { RawStrategyListResponse } from '@features/strategy/models/strategy.model';

const LIST_RESPONSE: RawStrategyListResponse = {
  count: 2,
  strategies: [
    {
      id: '1', name: 'Demo', description: 'Always holds', category: 'general', version: '1.0.0', owner: null,
      status: 'RUNNING', health: 'HEALTHY', is_registered: true,
      config: { priority: 0, max_positions: 1, max_trades_per_day: 5, trading_session: 'ANY', risk_profile: 'STANDARD', cooldown_seconds: 300, execution_mode: 'PAPER' },
      created_at: '2026-07-24T10:00:00Z', updated_at: '2026-07-24T10:00:00Z',
      builder_status: 'DRAFT', builder_definition: null,
    },
    {
      id: '2', name: 'Ghost', description: null, category: 'momentum', version: '1.0.0', owner: null,
      status: 'DISABLED', health: 'OFFLINE', is_registered: false,
      config: { priority: 0, max_positions: 1, max_trades_per_day: 5, trading_session: 'ANY', risk_profile: 'STANDARD', cooldown_seconds: 300, execution_mode: 'PAPER' },
      created_at: '2026-07-24T10:00:00Z', updated_at: '2026-07-24T10:00:00Z',
      builder_status: 'DRAFT', builder_definition: null,
    },
  ],
};

function setup() {
  FakeWebSocket.instances = [];
  TestBed.configureTestingModule({
    imports: [StrategyComponent],
    providers: [
      provideTestAppEnvironment(),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: WEBSOCKET_CTOR, useValue: FakeWebSocket },
    ],
  });
  const fixture = TestBed.createComponent(StrategyComponent);
  const httpMock = TestBed.inject(HttpTestingController);
  const preferences = TestBed.inject(StrategyPreferencesService);
  fixture.detectChanges(); // ngOnInit -> refresh()
  return { fixture, httpMock, preferences };
}

function flushList(httpMock: HttpTestingController): void {
  httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush(LIST_RESPONSE);
}

function table(fixture: ReturnType<typeof setup>['fixture']): StrategyTableComponent {
  return fixture.debugElement.query(By.directive(StrategyTableComponent)).componentInstance;
}

function detailPanel(fixture: ReturnType<typeof setup>['fixture']): StrategyDetailPanelComponent {
  return fixture.debugElement.query(By.directive(StrategyDetailPanelComponent)).componentInstance;
}

function categoryList(fixture: ReturnType<typeof setup>['fixture']): StrategyCategoryListComponent {
  return fixture.debugElement.query(By.directive(StrategyCategoryListComponent)).componentInstance;
}

describe('StrategyComponent', () => {
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('ngOnInit triggers a refresh, and the loaded strategies reach the table', () => {
    const { fixture, httpMock } = setup();
    flushList(httpMock);
    fixture.detectChanges();

    expect(table(fixture).strategies().map((s) => s.name)).toEqual(['Demo', 'Ghost']);
  });

  it('selecting a row loads statistics and recent signals for that strategy', () => {
    const { fixture, httpMock } = setup();
    flushList(httpMock);
    fixture.detectChanges();

    table(fixture).rowSelected.emit('Demo');
    fixture.detectChanges();

    httpMock.expectOne((r) => r.url === `${API_PATHS.strategies}/Demo/statistics`).flush({
      strategy_name: 'Demo', signals_generated: 3, approved: null, rejected: null, executed: 1,
      success_rate: 100, win_ratio: 100, avg_holding_time_seconds: 60, avg_profit: 50, avg_loss: null,
      last_execution: '2026-07-24T09:00:00Z',
    });
    httpMock.expectOne((r) => r.url === `${API_PATHS.strategies}/Demo/signals`).flush([]);
    fixture.detectChanges();

    expect(detailPanel(fixture).strategy()?.name).toBe('Demo');
    expect(detailPanel(fixture).statistics()?.signalsGenerated).toBe(3);
  });

  it('enabling a disabled strategy posts to /enable and patches the list with the response', () => {
    const { fixture, httpMock } = setup();
    flushList(httpMock);
    fixture.detectChanges();

    table(fixture).enableClicked.emit('Ghost');

    const req = httpMock.expectOne((r) => r.url === `${API_PATHS.strategies}/Ghost/enable`);
    expect(req.request.method).toBe('POST');
    req.flush({ ...LIST_RESPONSE.strategies[1], status: 'RUNNING', health: 'HEALTHY', is_registered: false });
    fixture.detectChanges();

    expect(table(fixture).strategies().find((s) => s.name === 'Ghost')?.status).toBe('RUNNING');
  });

  it('toggling a favorite from the table persists via StrategyPreferencesService', () => {
    const { fixture, httpMock, preferences } = setup();
    flushList(httpMock);
    fixture.detectChanges();

    table(fixture).favoriteToggled.emit('Demo');
    fixture.detectChanges();

    expect(preferences.isFavorite('Demo')).toBe(true);
  });

  it('the "Disabled" group filter narrows the table to only disabled strategies', () => {
    const { fixture, httpMock } = setup();
    flushList(httpMock);
    fixture.detectChanges();

    categoryList(fixture).groupSelected.emit('disabled');
    fixture.detectChanges();

    expect(table(fixture).strategies().map((s) => s.name)).toEqual(['Ghost']);
  });
});
