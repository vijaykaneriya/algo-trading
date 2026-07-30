import { TestBed } from '@angular/core/testing';

import { CreateStrategyDialogComponent } from '@features/strategy-builder/components/create-strategy-dialog/create-strategy-dialog.component';

function setup() {
  TestBed.configureTestingModule({ imports: [CreateStrategyDialogComponent] });
  const fixture = TestBed.createComponent(CreateStrategyDialogComponent);
  fixture.componentRef.setInput('visible', true);
  fixture.detectChanges();
  return fixture;
}

describe('CreateStrategyDialogComponent', () => {
  it('does not render when not visible', () => {
    TestBed.configureTestingModule({ imports: [CreateStrategyDialogComponent] });
    const fixture = TestBed.createComponent(CreateStrategyDialogComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.modal')).toBeFalsy();
  });

  it('the form is invalid until a name is entered', () => {
    const fixture = setup();
    expect(fixture.componentInstance['form'].invalid).toBe(true);
  });

  it('emits created with the form value on submit', () => {
    const fixture = setup();
    let emitted: unknown;
    fixture.componentInstance.created.subscribe((v) => (emitted = v));

    const nameInput = fixture.nativeElement.querySelector('#strategy-name') as HTMLInputElement;
    nameInput.value = 'My_Strategy';
    nameInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    fixture.nativeElement.querySelector('form').dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    expect(emitted).toEqual({ name: 'My_Strategy', description: '', category: 'general' });
  });

  it('does not emit created for an invalid name', () => {
    const fixture = setup();
    let emitted: unknown;
    fixture.componentInstance.created.subscribe((v) => (emitted = v));

    fixture.nativeElement.querySelector('form').dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    expect(emitted).toBeUndefined();
  });

  it('emits cancelled when the close button is clicked', () => {
    const fixture = setup();
    let cancelled = false;
    fixture.componentInstance.cancelled.subscribe(() => (cancelled = true));

    (fixture.nativeElement.querySelector('.btn-close') as HTMLButtonElement).click();

    expect(cancelled).toBe(true);
  });
});
