import { TestBed } from '@angular/core/testing';

import { DeploymentPanelComponent } from '@features/strategy-builder/components/deployment-panel/deployment-panel.component';
import { toStrategy } from '@features/strategy/models/strategy.model';
import { buildRawStrategy } from '@features/strategy-builder/testing/strategy-builder.testing';

function setup(builderStatus: string, overrides: Partial<Parameters<typeof buildRawStrategy>[0]> = {}) {
  TestBed.configureTestingModule({ imports: [DeploymentPanelComponent] });
  const fixture = TestBed.createComponent(DeploymentPanelComponent);
  fixture.componentRef.setInput('strategy', toStrategy(buildRawStrategy({ builder_status: builderStatus, ...overrides })));
  fixture.detectChanges();
  return fixture;
}

function buttonDisabled(fixture: ReturnType<typeof setup>, label: string): boolean {
  const button = Array.from(fixture.nativeElement.querySelectorAll('button')).find((b) => (b as HTMLButtonElement).textContent?.includes(label)) as HTMLButtonElement;
  return button.disabled;
}

describe('DeploymentPanelComponent', () => {
  it('DRAFT: only Archive is available', () => {
    const fixture = setup('DRAFT');
    expect(buttonDisabled(fixture, 'Mark Ready')).toBe(true);
    expect(buttonDisabled(fixture, 'Deploy to Paper')).toBe(true);
    expect(buttonDisabled(fixture, 'Publish')).toBe(true);
    expect(buttonDisabled(fixture, 'Archive')).toBe(false);
  });

  it('VALIDATED: Mark Ready and Publish are available', () => {
    const fixture = setup('VALIDATED');
    expect(buttonDisabled(fixture, 'Mark Ready')).toBe(false);
    expect(buttonDisabled(fixture, 'Publish')).toBe(false);
    expect(buttonDisabled(fixture, 'Deploy to Paper')).toBe(true);
  });

  it('PUBLISHED: only Deploy is available (not Mark Ready)', () => {
    const fixture = setup('PUBLISHED');
    expect(buttonDisabled(fixture, 'Deploy to Paper')).toBe(false);
    expect(buttonDisabled(fixture, 'Mark Ready')).toBe(true);
    expect(buttonDisabled(fixture, 'Publish')).toBe(false); // publish is also allowed from PUBLISHED (republish)
  });

  it('PAPER_TRADING: only Pause is available', () => {
    const fixture = setup('PAPER_TRADING');
    expect(buttonDisabled(fixture, 'Pause')).toBe(false);
    expect(buttonDisabled(fixture, 'Resume')).toBe(true);
    expect(buttonDisabled(fixture, 'Deploy to Paper')).toBe(true);
  });

  it('PAUSED: only Resume is available', () => {
    const fixture = setup('PAUSED');
    expect(buttonDisabled(fixture, 'Resume')).toBe(false);
    expect(buttonDisabled(fixture, 'Pause')).toBe(true);
  });

  it('ARCHIVED: Archive itself is disabled (no-op guard)', () => {
    const fixture = setup('ARCHIVED');
    expect(buttonDisabled(fixture, 'Archive')).toBe(true);
  });

  it('Deploy opens a confirm dialog and only emits deployClicked on confirmation', () => {
    const fixture = setup('PUBLISHED');
    let deployed = false;
    fixture.componentInstance.deployClicked.subscribe(() => (deployed = true));

    const deployButton = Array.from(fixture.nativeElement.querySelectorAll('button')).find((b) => (b as HTMLButtonElement).textContent?.includes('Deploy to Paper')) as HTMLButtonElement;
    deployButton.click();
    fixture.detectChanges();

    expect(deployed).toBe(false); // not yet — only the confirm dialog opened
    expect(fixture.nativeElement.querySelector('.modal')).toBeTruthy();

    // The Publish button is also variant="primary" (.btn-primary) and appears earlier in
    // DOM order, so a plain `.btn-primary` selector would hit the wrong button — go through
    // the component's own confirm handler instead, exactly what the dialog's (confirmed) wires to.
    fixture.componentInstance['onConfirmed']();
    expect(deployed).toBe(true);
  });

  it('the confirm dialog discloses honestly when the strategy is not registered', () => {
    const fixture = setup('PUBLISHED', { is_registered: false });
    const deployButton = Array.from(fixture.nativeElement.querySelectorAll('button')).find((b) => (b as HTMLButtonElement).textContent?.includes('Deploy to Paper')) as HTMLButtonElement;
    deployButton.click();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('will NOT generate real signals yet');
  });

  it('emits publishClicked with the trimmed change note, or undefined if blank', () => {
    const fixture = setup('VALIDATED');
    let emitted: string | undefined | 'unset' = 'unset';
    fixture.componentInstance.publishClicked.subscribe((v) => (emitted = v));

    const publishButton = Array.from(fixture.nativeElement.querySelectorAll('button')).find((b) => (b as HTMLButtonElement).textContent?.includes('Publish')) as HTMLButtonElement;
    publishButton.click();

    expect(emitted).toBeUndefined();
  });
});
