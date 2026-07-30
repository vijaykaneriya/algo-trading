import { TestBed } from '@angular/core/testing';

import { ConfigurationTabComponent } from '@features/risk-center/tabs/configuration-tab/configuration-tab.component';
import { buildRiskConfig } from '@features/risk-center/testing/risk-center.testing';
import type { RiskConfig } from '@features/risk-center/models/risk-config.model';

function setup(config: RiskConfig) {
  TestBed.configureTestingModule({ imports: [ConfigurationTabComponent] });
  const fixture = TestBed.createComponent(ConfigurationTabComponent);
  fixture.componentRef.setInput('config', config);
  fixture.detectChanges();
  return fixture;
}

describe('ConfigurationTabComponent', () => {
  it('populates the form from the config input', () => {
    const fixture = setup(buildRiskConfig({ maxOpenPositions: 7 }));
    expect(fixture.componentInstance['form'].getRawValue().maxOpenPositions).toBe(7);
    expect(fixture.componentInstance['form'].pristine).toBe(true);
  });

  it('clicking Save Changes does NOT emit confirmedSave — it only opens the confirm dialog', () => {
    const fixture = setup(buildRiskConfig({ maxOpenPositions: 5 }));
    let emitted: unknown;
    fixture.componentInstance.confirmedSave.subscribe((patch) => (emitted = patch));

    fixture.componentInstance['form'].patchValue({ maxOpenPositions: 9 });
    fixture.componentInstance['onSaveClicked']();
    fixture.detectChanges();

    expect(emitted).toBeUndefined();
    expect(fixture.componentInstance['confirmVisible']()).toBe(true);
    expect(fixture.nativeElement.querySelector('.modal')).toBeTruthy();
  });

  it('confirming the dialog emits confirmedSave with only the diffed fields', () => {
    const fixture = setup(buildRiskConfig({ maxOpenPositions: 5 }));
    let emitted: Partial<RiskConfig> | undefined;
    fixture.componentInstance.confirmedSave.subscribe((patch) => (emitted = patch));

    fixture.componentInstance['form'].patchValue({ maxOpenPositions: 9 });
    fixture.componentInstance['onSaveClicked']();
    fixture.componentInstance['onConfirmed']();
    fixture.detectChanges();

    expect(emitted).toEqual({ maxOpenPositions: 9 });
    expect(fixture.componentInstance['confirmVisible']()).toBe(false);
  });

  it('cancelling the dialog does not emit confirmedSave and leaves the form dirty/untouched', () => {
    const fixture = setup(buildRiskConfig({ maxOpenPositions: 5 }));
    let emitted: unknown;
    fixture.componentInstance.confirmedSave.subscribe((patch) => (emitted = patch));

    fixture.componentInstance['form'].patchValue({ maxOpenPositions: 9 });
    fixture.componentInstance['onSaveClicked']();
    fixture.componentInstance['onCancelled']();
    fixture.detectChanges();

    expect(emitted).toBeUndefined();
    expect(fixture.componentInstance['confirmVisible']()).toBe(false);
    expect(fixture.componentInstance['form'].getRawValue().maxOpenPositions).toBe(9); // edit preserved
  });

  it('clicking Save with no actual changes does nothing (no dialog, no emission)', () => {
    const fixture = setup(buildRiskConfig());
    fixture.componentInstance['onSaveClicked']();
    fixture.detectChanges();
    expect(fixture.componentInstance['confirmVisible']()).toBe(false);
  });

  it('re-syncs the form when the config input changes (e.g. after a successful save)', () => {
    const fixture = setup(buildRiskConfig({ maxOpenPositions: 5 }));
    fixture.componentInstance['form'].patchValue({ maxOpenPositions: 999 });

    fixture.componentRef.setInput('config', buildRiskConfig({ maxOpenPositions: 9 }));
    fixture.detectChanges();

    expect(fixture.componentInstance['form'].getRawValue().maxOpenPositions).toBe(9);
    expect(fixture.componentInstance['form'].pristine).toBe(true);
  });
});
