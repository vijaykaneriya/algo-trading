import { TestBed } from '@angular/core/testing';
import { QuickActionCardComponent } from '@features/dashboard/components/quick-action-card/quick-action-card.component';

function setup(inputs: Partial<{ icon: string; label: string; disabled: boolean; loading: boolean; infoText: string }> = {}) {
  TestBed.configureTestingModule({ imports: [QuickActionCardComponent] });
  const fixture = TestBed.createComponent(QuickActionCardComponent);
  fixture.componentRef.setInput('icon', inputs.icon ?? 'bi-arrow-clockwise');
  fixture.componentRef.setInput('label', inputs.label ?? 'Refresh Dashboard');
  if (inputs.disabled !== undefined) fixture.componentRef.setInput('disabled', inputs.disabled);
  if (inputs.loading !== undefined) fixture.componentRef.setInput('loading', inputs.loading);
  if (inputs.infoText !== undefined) fixture.componentRef.setInput('infoText', inputs.infoText);
  fixture.detectChanges();
  return fixture;
}

describe('QuickActionCardComponent', () => {
  it('renders the label', () => {
    const fixture = setup({ label: 'Pause Trading' });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Pause Trading');
  });

  it('emits clicked when the button is pressed', () => {
    const fixture = setup();
    let emitted = false;
    fixture.componentInstance.clicked.subscribe(() => (emitted = true));
    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();
    expect(emitted).toBe(true);
  });

  it('disables the button and suppresses clicks when disabled=true', () => {
    const fixture = setup({ disabled: true });
    let emitted = false;
    fixture.componentInstance.clicked.subscribe(() => (emitted = true));
    const button = fixture.nativeElement.querySelector('button') as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    button.click();
    expect(emitted).toBe(false);
  });

  it('renders no info icon when infoText is not provided', () => {
    const fixture = setup();
    expect((fixture.nativeElement as HTMLElement).querySelector('app-info-icon')).toBeFalsy();
  });

  it('renders an info icon with the given hover text when infoText is provided, without triggering clicked', () => {
    const fixture = setup({ infoText: 'Explains what this action does.' });
    const icon = (fixture.nativeElement as HTMLElement).querySelector('app-info-icon i');
    expect(icon).toBeTruthy();
    expect(icon?.getAttribute('title')).toBe('Explains what this action does.');

    let emitted = false;
    fixture.componentInstance.clicked.subscribe(() => (emitted = true));
    (icon as HTMLElement).dispatchEvent(new MouseEvent('click', { bubbles: true }));
    expect(emitted).toBe(false);
  });
});
