import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';

import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import { VersionHistoryPanelComponent } from '@features/strategy-builder/components/version-history-panel/version-history-panel.component';
import { VersionService } from '@features/strategy-builder/services/version.service';
import { buildRawStrategyVersion } from '@features/strategy-builder/testing/strategy-builder.testing';
import { toStrategyVersion } from '@features/strategy-builder/models/strategy-version.model';

function setup(versions = [toStrategyVersion(buildRawStrategyVersion())]) {
  TestBed.configureTestingModule({
    imports: [VersionHistoryPanelComponent],
    providers: [VersionService, provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting()],
  });
  const fixture = TestBed.createComponent(VersionHistoryPanelComponent);
  fixture.componentRef.setInput('versions', versions);
  fixture.detectChanges();
  return fixture;
}

describe('VersionHistoryPanelComponent', () => {
  it('shows the empty state when there are no versions', () => {
    const fixture = setup([]);
    expect(fixture.nativeElement.textContent).toContain('No versions yet');
  });

  it('renders one row per version', () => {
    const fixture = setup([
      toStrategyVersion(buildRawStrategyVersion({ id: 'v1', version: '1.1.0' })),
      toStrategyVersion(buildRawStrategyVersion({ id: 'v2', version: '1.2.0' })),
    ]);
    expect(fixture.nativeElement.querySelectorAll('tbody tr').length).toBe(2);
  });

  it('emits createVersionClicked', () => {
    const fixture = setup();
    let clicked = false;
    fixture.componentInstance.createVersionClicked.subscribe(() => (clicked = true));
    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();
    expect(clicked).toBe(true);
  });

  it('Restore opens a confirm dialog and only emits restoreClicked on confirmation', () => {
    const fixture = setup();
    let restored: string | undefined;
    fixture.componentInstance.restoreClicked.subscribe((v) => (restored = v));

    (fixture.nativeElement.querySelector('[title="Restore as Draft"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(restored).toBeUndefined();

    (fixture.nativeElement.querySelector('.btn-danger') as HTMLButtonElement).click();
    expect(restored).toBe('1.1.0');
  });

  it('selecting two versions computes a diff', () => {
    const before = buildRawStrategyVersion({ id: 'v1', version: '1.0.0' });
    before.definition_snapshot.entry_rules.blocks = [{ id: 'a', type: 'RSI', enabled: true, order: 0, params: {} }];
    const after = buildRawStrategyVersion({ id: 'v2', version: '1.1.0' });
    after.definition_snapshot.entry_rules.blocks = [{ id: 'a', type: 'RSI', enabled: true, order: 0, params: {} }, { id: 'b', type: 'MACD', enabled: true, order: 1, params: {} }];

    const fixture = setup([toStrategyVersion(before), toStrategyVersion(after)]);
    const checkboxes = fixture.nativeElement.querySelectorAll('input[type="checkbox"]') as NodeListOf<HTMLInputElement>;
    checkboxes[0].click();
    checkboxes[1].click();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Added MACD');
  });

  it('a rolling selection keeps only the two most recent checks', () => {
    const fixture = setup([
      toStrategyVersion(buildRawStrategyVersion({ id: 'v1', version: '1.0.0' })),
      toStrategyVersion(buildRawStrategyVersion({ id: 'v2', version: '1.1.0' })),
      toStrategyVersion(buildRawStrategyVersion({ id: 'v3', version: '1.2.0' })),
    ]);
    const checkboxes = fixture.nativeElement.querySelectorAll('input[type="checkbox"]') as NodeListOf<HTMLInputElement>;
    checkboxes[0].click();
    checkboxes[1].click();
    checkboxes[2].click();
    fixture.detectChanges();

    expect(fixture.componentInstance['compareSelection']()).toEqual(['1.1.0', '1.2.0']);
  });
});
