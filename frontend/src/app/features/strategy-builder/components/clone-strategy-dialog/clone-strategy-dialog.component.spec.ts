import { TestBed } from '@angular/core/testing';

import { CloneStrategyDialogComponent } from '@features/strategy-builder/components/clone-strategy-dialog/clone-strategy-dialog.component';

function setup(sourceName = 'Source') {
  TestBed.configureTestingModule({ imports: [CloneStrategyDialogComponent] });
  const fixture = TestBed.createComponent(CloneStrategyDialogComponent);
  fixture.componentRef.setInput('visible', true);
  fixture.componentRef.setInput('sourceName', sourceName);
  fixture.detectChanges();
  return fixture;
}

describe('CloneStrategyDialogComponent', () => {
  it('shows the source strategy name in the title', () => {
    const fixture = setup('MyStrategy');
    expect((fixture.nativeElement.textContent as string)).toContain("Clone 'MyStrategy'");
  });

  it('emits cloned with the new name on submit', () => {
    const fixture = setup();
    let emitted: string | undefined;
    fixture.componentInstance.cloned.subscribe((v) => (emitted = v));

    const input = fixture.nativeElement.querySelector('#clone-new-name') as HTMLInputElement;
    input.value = 'Source_Copy';
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    fixture.nativeElement.querySelector('form').dispatchEvent(new Event('submit'));

    expect(emitted).toBe('Source_Copy');
  });

  it('does not emit for an empty name', () => {
    const fixture = setup();
    let emitted: string | undefined;
    fixture.componentInstance.cloned.subscribe((v) => (emitted = v));

    fixture.nativeElement.querySelector('form').dispatchEvent(new Event('submit'));

    expect(emitted).toBeUndefined();
  });
});
