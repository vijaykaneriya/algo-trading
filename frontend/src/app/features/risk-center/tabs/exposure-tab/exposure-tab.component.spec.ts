import { TestBed } from '@angular/core/testing';

import { ExposureTabComponent } from '@features/risk-center/tabs/exposure-tab/exposure-tab.component';
import { buildBrokerPosition } from '@features/risk-center/testing/risk-center.testing';
import { aggregateExposure } from '@features/risk-center/utils/risk-exposure.util';

describe('ExposureTabComponent', () => {
  it('labels Long/Short and Sector as N/A, distinct copy from an honest "unavailable" gap', () => {
    TestBed.configureTestingModule({ imports: [ExposureTabComponent] });
    const fixture = TestBed.createComponent(ExposureTabComponent);
    fixture.componentRef.setInput('exposure', aggregateExposure([buildBrokerPosition()]));
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('N/A — this platform only ever buys options');
    expect(text).toContain('N/A — single-underlying');
    // Distinct from the "Not available" copy used for genuine backend gaps elsewhere in this feature.
    expect(text).not.toContain('Not available — no such');
  });

  it('discloses the by-instrument/strategy/underlying breakdown as client-aggregated, not backend-computed', () => {
    TestBed.configureTestingModule({ imports: [ExposureTabComponent] });
    const fixture = TestBed.createComponent(ExposureTabComponent);
    fixture.componentRef.setInput('exposure', aggregateExposure([buildBrokerPosition()]));
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('aggregated client-side from live positions');
  });

  it('shows "Not available" for Portfolio Exposure when no limits snapshot exists, not a fabricated number', () => {
    TestBed.configureTestingModule({ imports: [ExposureTabComponent] });
    const fixture = TestBed.createComponent(ExposureTabComponent);
    fixture.componentRef.setInput('exposure', aggregateExposure([]));
    fixture.componentRef.setInput('limits', null);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Not available — no snapshot yet');
  });
});
