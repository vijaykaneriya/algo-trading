import { TestBed } from '@angular/core/testing';

import { ValidationPanelComponent } from '@features/strategy-builder/components/validation-panel/validation-panel.component';

function setup() {
  TestBed.configureTestingModule({ imports: [ValidationPanelComponent] });
  return TestBed.createComponent(ValidationPanelComponent);
}

describe('ValidationPanelComponent', () => {
  it('shows "not yet validated" when no result has ever been set', () => {
    const fixture = setup();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Not yet validated in this session.');
  });

  it('shows a success banner and no errors list for a valid result', () => {
    const fixture = setup();
    fixture.componentRef.setInput('result', { valid: true, errors: [], warnings: [] });
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Valid — ready to Publish.');
    expect(fixture.nativeElement.querySelector('.alert-danger')).toBeFalsy();
  });

  it('shows errors and warnings for an invalid result', () => {
    const fixture = setup();
    fixture.componentRef.setInput('result', { valid: false, errors: ['At least one Exit Rule is required.'], warnings: ['Duplicate rule.'] });
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('At least one Exit Rule is required.');
    expect(text).toContain('Duplicate rule.');
  });

  it('shows a dirty hint when there are unsaved changes', () => {
    const fixture = setup();
    fixture.componentRef.setInput('dirty', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('unsaved changes');
  });

  it('emits validateClicked when the button is clicked', () => {
    const fixture = setup();
    fixture.detectChanges();
    let clicked = false;
    fixture.componentInstance.validateClicked.subscribe(() => (clicked = true));

    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();

    expect(clicked).toBe(true);
  });
});
