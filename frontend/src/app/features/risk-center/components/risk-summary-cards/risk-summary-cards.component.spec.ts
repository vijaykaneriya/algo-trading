import type { ComponentFixture } from '@angular/core/testing';
import { TestBed } from '@angular/core/testing';

import { RiskSummaryCardsComponent } from '@features/risk-center/components/risk-summary-cards/risk-summary-cards.component';
import { buildBrokerPosition, buildRawRiskLimits, buildRiskConfig, buildWallet } from '@features/risk-center/testing/risk-center.testing';
import { toRiskLimitsSnapshot } from '@features/risk-center/models/risk-limits.model';
import { computeMarginUtilization } from '@features/risk-center/utils/risk-margin.util';
import { aggregateExposure } from '@features/risk-center/utils/risk-exposure.util';

describe('RiskSummaryCardsComponent', () => {
  let fixture: ComponentFixture<RiskSummaryCardsComponent>;

  beforeEach(() => {
    TestBed.configureTestingModule({ imports: [RiskSummaryCardsComponent] });
    fixture = TestBed.createComponent(RiskSummaryCardsComponent);
    const wallet = buildWallet({ available_margin: 900000, blocked_margin: 100000, net_worth: 1000000 });
    const limits = toRiskLimitsSnapshot(buildRawRiskLimits({ portfolio_exposure_percent: 30, remaining_daily_loss: 8000 }));
    fixture.componentRef.setInput('riskLevel', 'LOW');
    fixture.componentRef.setInput('latestRiskScore', 80);
    fixture.componentRef.setInput('wallet', wallet);
    fixture.componentRef.setInput('marginUtilization', computeMarginUtilization(wallet));
    fixture.componentRef.setInput('limits', limits);
    fixture.componentRef.setInput('config', buildRiskConfig({ maxDailyLoss: 10000 }));
    fixture.componentRef.setInput('exposure', aggregateExposure([buildBrokerPosition()]));
    fixture.componentRef.setInput('violationsRecorded', 3);
    fixture.componentRef.setInput('lastRefreshedAt', new Date());
    fixture.detectChanges();
  });

  it('renders all 13 cards (12 numeric + Last Updated)', () => {
    const cards = fixture.nativeElement.querySelectorAll('app-risk-summary-card');
    expect(cards.length).toBe(12);
    expect(fixture.nativeElement.textContent).toContain('Last Updated');
  });

  it('renders exactly 4 unavailable cards (Current Drawdown, Daily Drawdown, Active Alerts, plus Overall Risk Level only when there is no history)', () => {
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    const occurrences = text.split('Not available').length - 1;
    expect(occurrences).toBe(3);
  });

  it('shows Overall Risk Level as unavailable when there is no recent risk history', () => {
    fixture.componentRef.setInput('latestRiskScore', null);
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text.split('Not available').length - 1).toBe(4);
  });

  it('renders real backend-sourced Portfolio Exposure distinctly from real-derived Open Exposure', () => {
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Portfolio Exposure');
    expect(text).toContain('Open Exposure');
    expect(text).toContain('derived'); // the "derived" tag appears on real-derived cards
  });

  it('shows Portfolio Exposure AND Daily Risk Used as unavailable (not a fabricated 0%) when limits is null — the fresh-backend-restart case', () => {
    fixture.componentRef.setInput('limits', null);
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    // Base 3 (Current/Daily Drawdown, Active Alerts) + Daily Risk Used + Portfolio Exposure, both of which depend on `limits`.
    expect(text.split('Not available').length - 1).toBe(5);
  });
});
