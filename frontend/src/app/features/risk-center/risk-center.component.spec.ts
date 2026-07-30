import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { RiskCenterComponent } from '@features/risk-center/risk-center.component';
import { ConfigurationTabComponent } from '@features/risk-center/tabs/configuration-tab/configuration-tab.component';
import { ViolationsTabComponent } from '@features/risk-center/tabs/violations-tab/violations-tab.component';
import { buildBrokerPosition, buildRawRiskConfig, buildRawRiskLimits, buildRawRiskStatus, buildWallet } from '@features/risk-center/testing/risk-center.testing';
import type { RawRiskDecision } from '@features/decision-center/models/risk-evaluation.model';

function setup() {
  TestBed.configureTestingModule({
    imports: [RiskCenterComponent],
    providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const fixture = TestBed.createComponent(RiskCenterComponent);
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.detectChanges(); // ngOnInit -> refresh()
  httpMock.expectOne((r) => r.url === API_PATHS.riskStatus).flush(buildRawRiskStatus());
  httpMock.expectOne((r) => r.url === API_PATHS.brokerWallet).flush(buildWallet());
  httpMock.expectOne((r) => r.url === API_PATHS.brokerOpenPositions).flush([buildBrokerPosition()]);
  httpMock.expectOne((r) => r.url === API_PATHS.riskLimits).flush(buildRawRiskLimits());
  httpMock.expectOne((r) => r.url === API_PATHS.riskHistory).flush({ count: 0, history: [] });
  fixture.detectChanges();

  return { fixture, httpMock };
}

describe('RiskCenterComponent', () => {
  it('defaults to the Overview tab, showing the summary cards', () => {
    const { fixture } = setup();
    expect(fixture.nativeElement.querySelectorAll('app-risk-summary-card').length).toBe(12);
    expect(fixture.debugElement.query(By.directive(ViolationsTabComponent))).toBeFalsy();
  });

  it('switching to the Violations tab lazily fetches violations exactly once', () => {
    const { fixture, httpMock } = setup();
    const violationsButton = Array.from(fixture.nativeElement.querySelectorAll('.nav-link') as NodeListOf<HTMLButtonElement>).find((b) =>
      b.textContent?.includes('Violations'),
    )!;
    violationsButton.click();
    fixture.detectChanges();

    httpMock
      .expectOne((r) => r.url === API_PATHS.riskViolations)
      .flush([
        {
          allowed: false, rule: 'max_open_positions', reason: 'exceeded', timestamp: '2026-07-25T10:00:00Z', status: 'REJECTED',
          rule_results: [], risk_score: 20, remaining_daily_loss: null, remaining_daily_trades: null,
          remaining_margin: null, portfolio_exposure_percent: null,
        } satisfies RawRiskDecision,
      ]);
    fixture.detectChanges();

    const table = fixture.debugElement.query(By.directive(ViolationsTabComponent)).componentInstance as ViolationsTabComponent;
    expect(table.violations().length).toBe(1);

    // switching away and back doesn't re-fetch
    const overviewButton = Array.from(fixture.nativeElement.querySelectorAll('.nav-link') as NodeListOf<HTMLButtonElement>).find((b) =>
      b.textContent?.includes('Overview'),
    )!;
    overviewButton.click();
    violationsButton.click();
    fixture.detectChanges();
    httpMock.expectNone((r) => r.url === API_PATHS.riskViolations);
  });

  it('switching to the Configuration tab fetches config, and re-fetches on every subsequent visit', () => {
    const { fixture, httpMock } = setup();
    const configButton = Array.from(fixture.nativeElement.querySelectorAll('.nav-link') as NodeListOf<HTMLButtonElement>).find((b) =>
      b.textContent?.includes('Configuration'),
    )!;
    configButton.click();
    fixture.detectChanges();
    httpMock.expectOne((r) => r.url === API_PATHS.riskConfig).flush(buildRawRiskConfig({ max_open_positions: 5 }));
    fixture.detectChanges();
    let configTab = fixture.debugElement.query(By.directive(ConfigurationTabComponent)).componentInstance as ConfigurationTabComponent;
    expect(configTab.config()?.maxOpenPositions).toBe(5);

    const overviewButton = Array.from(fixture.nativeElement.querySelectorAll('.nav-link') as NodeListOf<HTMLButtonElement>).find((b) =>
      b.textContent?.includes('Overview'),
    )!;
    overviewButton.click();
    configButton.click();
    fixture.detectChanges();
    httpMock.expectOne((r) => r.url === API_PATHS.riskConfig).flush(buildRawRiskConfig({ max_open_positions: 9 }));
    fixture.detectChanges();
    configTab = fixture.debugElement.query(By.directive(ConfigurationTabComponent)).componentInstance as ConfigurationTabComponent;
    expect(configTab.config()?.maxOpenPositions).toBe(9);
  });
});
