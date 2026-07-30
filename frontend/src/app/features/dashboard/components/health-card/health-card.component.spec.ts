import { TestBed } from '@angular/core/testing';
import { HealthCardComponent } from '@features/dashboard/components/health-card/health-card.component';

function setup(inputs: Partial<{ label: string; statusLabel: string; tone: string; infoText: string }> = {}) {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({ imports: [HealthCardComponent] });
  const fixture = TestBed.createComponent(HealthCardComponent);
  fixture.componentRef.setInput('label', inputs.label ?? 'Database');
  fixture.componentRef.setInput('statusLabel', inputs.statusLabel ?? 'Healthy');
  if (inputs.tone) fixture.componentRef.setInput('tone', inputs.tone);
  if (inputs.infoText) fixture.componentRef.setInput('infoText', inputs.infoText);
  fixture.detectChanges();
  return fixture;
}

describe('HealthCardComponent', () => {
  it('renders the label and status text', () => {
    const fixture = setup();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Database');
    expect(el.textContent).toContain('Healthy');
  });

  it('maps each tone to the corresponding badge variant', () => {
    const cases: [string, string][] = [
      ['success', 'text-bg-success'],
      ['warning', 'text-bg-warning'],
      ['danger', 'text-bg-danger'],
      ['info', 'text-bg-info'],
      ['neutral', 'text-bg-secondary'],
    ];
    for (const [tone, expectedClass] of cases) {
      const fixture = setup({ tone });
      const badge = fixture.nativeElement.querySelector('.badge');
      expect(badge.className).toContain(expectedClass);
    }
  });

  it('renders no info icon when infoText is not provided', () => {
    const fixture = setup();
    expect((fixture.nativeElement as HTMLElement).querySelector('app-info-icon')).toBeFalsy();
  });

  it('renders an info icon with the given hover text when infoText is provided', () => {
    const fixture = setup({ infoText: 'Explains what this status means.' });
    const icon = (fixture.nativeElement as HTMLElement).querySelector('app-info-icon i');
    expect(icon).toBeTruthy();
    expect(icon?.getAttribute('title')).toBe('Explains what this status means.');
  });
});
