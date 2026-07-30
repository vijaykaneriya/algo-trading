import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';

import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import { StrategyEditorComponent } from '@features/strategy-builder/components/strategy-editor/strategy-editor.component';
import { DeploymentPanelComponent } from '@features/strategy-builder/components/deployment-panel/deployment-panel.component';
import { VersionHistoryPanelComponent } from '@features/strategy-builder/components/version-history-panel/version-history-panel.component';
import { VersionService } from '@features/strategy-builder/services/version.service';
import { toStrategy } from '@features/strategy/models/strategy.model';
import { buildRawStrategy } from '@features/strategy-builder/testing/strategy-builder.testing';
import { toStrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import { buildRawStrategyDefinition } from '@features/strategy-builder/testing/strategy-builder.testing';

function setup() {
  TestBed.configureTestingModule({
    imports: [StrategyEditorComponent],
    providers: [VersionService, provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting()],
  });
  const fixture = TestBed.createComponent(StrategyEditorComponent);
  fixture.componentRef.setInput('strategy', toStrategy(buildRawStrategy()));
  fixture.componentRef.setInput('definition', toStrategyDefinition(buildRawStrategyDefinition()));
  fixture.detectChanges();
  return fixture;
}

describe('StrategyEditorComponent', () => {
  it('shows the strategy name and builder status', () => {
    const fixture = setup();
    expect(fixture.nativeElement.textContent).toContain('MyStrategy');
    expect(fixture.nativeElement.textContent).toContain('DRAFT');
  });

  it('emits backClicked when Back to List is clicked', () => {
    const fixture = setup();
    let backClicked = false;
    fixture.componentInstance.backClicked.subscribe(() => (backClicked = true));

    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();

    expect(backClicked).toBe(true);
  });

  it('Save Draft is disabled until a field is edited', () => {
    const fixture = setup();
    expect(fixture.componentInstance['dirty']()).toBe(false);
  });

  it('editing metadata marks the form dirty and Save Draft emits the merged definition', () => {
    const fixture = setup();
    let emitted: unknown;
    fixture.componentInstance.saveClicked.subscribe((v) => (emitted = v));

    const authorInput = fixture.nativeElement.querySelector('#meta-author') as HTMLInputElement;
    authorInput.value = 'new-author';
    authorInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(fixture.componentInstance['dirty']()).toBe(true);

    fixture.componentInstance['onSaveClicked']();
    expect((emitted as { metadata: { author: string } }).metadata.author).toBe('new-author');
  });

  it('a new definition input resets dirty state (e.g. after a successful save)', () => {
    const fixture = setup();
    const authorInput = fixture.nativeElement.querySelector('#meta-author') as HTMLInputElement;
    authorInput.value = 'edited';
    authorInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(fixture.componentInstance['dirty']()).toBe(true);

    fixture.componentRef.setInput('definition', toStrategyDefinition(buildRawStrategyDefinition()));
    fixture.detectChanges();

    expect(fixture.componentInstance['dirty']()).toBe(false);
  });

  it('defaults to the Overview tab and switches to Rules on click', () => {
    const fixture = setup();
    expect(fixture.nativeElement.textContent).toContain('Metadata');

    const tabs = Array.from(fixture.nativeElement.querySelectorAll('.nav-link')) as HTMLButtonElement[];
    tabs.find((t) => t.textContent?.includes('Rules'))!.click();
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('app-strategy-canvas')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-strategy-metadata-form')).toBeFalsy();
  });

  it('a rule-section change from the canvas marks the form dirty and merges into the emitted definition', () => {
    const fixture = setup();
    fixture.componentInstance['selectTab']('rules' as never);
    fixture.detectChanges();

    const newEntryRules = { operator: 'OR' as const, blocks: [{ id: 'e1', type: 'RSI', enabled: true, order: 0, params: {} }] };
    fixture.componentInstance['onEntryRulesChanged'](newEntryRules);

    expect(fixture.componentInstance['dirty']()).toBe(true);
    expect(fixture.componentInstance['currentDefinition']().entryRules).toEqual(newEntryRules);

    let emitted: unknown;
    fixture.componentInstance.saveClicked.subscribe((v) => (emitted = v));
    fixture.componentInstance['onSaveClicked']();
    expect((emitted as { entryRules: typeof newEntryRules }).entryRules).toEqual(newEntryRules);
  });

  it('switching tabs preserves in-progress edits made on the other tab', () => {
    const fixture = setup();
    const authorInput = fixture.nativeElement.querySelector('#meta-author') as HTMLInputElement;
    authorInput.value = 'preserved-author';
    authorInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    fixture.componentInstance['selectTab']('rules' as never);
    fixture.detectChanges();
    fixture.componentInstance['selectTab']('overview' as never);
    fixture.detectChanges();

    expect((fixture.nativeElement.querySelector('#meta-author') as HTMLInputElement).value).toBe('preserved-author');
  });

  it('the Deploy & Versions tab hosts all three panels and emits tabActivated', () => {
    const fixture = setup();
    let activated: unknown;
    fixture.componentInstance.tabActivated.subscribe((t) => (activated = t));

    const tabs = Array.from(fixture.nativeElement.querySelectorAll('.nav-link')) as HTMLButtonElement[];
    tabs.find((t) => t.textContent?.includes('Deploy'))!.click();
    fixture.detectChanges();

    expect(activated).toBe('deploy');
    expect(fixture.nativeElement.querySelector('app-validation-panel')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-deployment-panel')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-version-history-panel')).toBeTruthy();
  });

  it('forwards the Deployment Panel and Version History Panel outputs to its own outputs', () => {
    const fixture = setup();
    fixture.componentInstance['selectTab']('deploy' as never);
    fixture.detectChanges();

    let deployed = false;
    let restored: string | undefined;
    fixture.componentInstance.deployClicked.subscribe(() => (deployed = true));
    fixture.componentInstance.restoreClicked.subscribe((v) => (restored = v));

    const deploymentPanel = fixture.debugElement.query(By.directive(DeploymentPanelComponent)).componentInstance as DeploymentPanelComponent;
    deploymentPanel.deployClicked.emit();
    expect(deployed).toBe(true);

    const versionPanel = fixture.debugElement.query(By.directive(VersionHistoryPanelComponent)).componentInstance as VersionHistoryPanelComponent;
    versionPanel.restoreClicked.emit('1.1.0');
    expect(restored).toBe('1.1.0');
  });
});
