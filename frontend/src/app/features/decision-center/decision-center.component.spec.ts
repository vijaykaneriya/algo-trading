import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { DecisionCenterComponent } from '@features/decision-center/decision-center.component';
import { DecisionTableComponent } from '@features/decision-center/components/decision-table/decision-table.component';
import { buildRawDecision } from '@features/decision-center/testing/decision.testing';
import type { RawDecisionConfig } from '@features/decision-center/models/decision.model';

const CONFIG_RESPONSE: RawDecisionConfig = {
  min_confidence_score: 0.5,
  cooldown_seconds: 60,
  duplicate_window_seconds: 30,
  allowed_sessions: ['MORNING'],
  max_pending_decisions: 5,
  stale_data_max_age_seconds: 10,
  decision_cache_ttl_seconds: 120,
  history_max_size: 100,
  weight_strategy_confidence: 0.4,
  weight_scanner_score: 0.3,
  weight_context_score: 0.2,
  weight_data_freshness: 0.1,
};

function setup() {
  TestBed.configureTestingModule({
    imports: [DecisionCenterComponent],
    providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const fixture = TestBed.createComponent(DecisionCenterComponent);
  const httpMock = TestBed.inject(HttpTestingController);
  httpMock.expectOne((r) => r.url === API_PATHS.decisionConfig).flush(CONFIG_RESPONSE);

  fixture.detectChanges(); // ngOnInit -> refresh()
  httpMock.expectOne((r) => r.url === API_PATHS.decisionCurrent).flush({ decision: null });
  httpMock.expectOne((r) => r.url === API_PATHS.decisionHistory).flush({ count: 1, history: [buildRawDecision()] });
  fixture.detectChanges();

  return { fixture, httpMock };
}

describe('DecisionCenterComponent', () => {
  it('loads decision history and renders it in the table', () => {
    const { fixture } = setup();
    const table = fixture.debugElement.query(By.directive(DecisionTableComponent)).componentInstance as DecisionTableComponent;
    expect(table.decisions().length).toBe(1);
  });

  it('selecting a row is reflected back onto the table as the selected key', () => {
    const { fixture } = setup();
    const table = fixture.debugElement.query(By.directive(DecisionTableComponent)).componentInstance as DecisionTableComponent;
    const decision = table.decisions()[0];
    const key = `${decision.instrument}::${decision.decisionTimestamp.toISOString()}`;

    table.rowSelected.emit(key);
    fixture.detectChanges();

    expect(table.selectedKey()).toBe(key);
  });
});
