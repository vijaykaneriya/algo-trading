import { TestBed } from '@angular/core/testing';
import { StatusCardComponent } from '@features/dashboard/components/status-card/status-card.component';

function setup(inputs: Partial<{ icon: string; title: string; statusLabel: string; tone: string; detail: string; infoText: string }> = {}) {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({ imports: [StatusCardComponent] });
  const fixture = TestBed.createComponent(StatusCardComponent);
  fixture.componentRef.setInput('title', inputs.title ?? 'Broker Status');
  fixture.componentRef.setInput('statusLabel', inputs.statusLabel ?? 'Healthy');
  if (inputs.icon) fixture.componentRef.setInput('icon', inputs.icon);
  if (inputs.tone) fixture.componentRef.setInput('tone', inputs.tone);
  if (inputs.detail) fixture.componentRef.setInput('detail', inputs.detail);
  if (inputs.infoText) fixture.componentRef.setInput('infoText', inputs.infoText);
  fixture.detectChanges();
  return fixture;
}

describe('StatusCardComponent', () => {
  it('renders the title and status label', () => {
    const fixture = setup();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Broker Status');
    expect(el.textContent).toContain('Healthy');
  });

  it('renders the detail line only when provided', () => {
    const withoutDetail = setup();
    expect((withoutDetail.nativeElement as HTMLElement).textContent).not.toContain('Net worth');

    const withDetail = setup({ detail: 'Net worth ₹1L' });
    expect((withDetail.nativeElement as HTMLElement).textContent).toContain('Net worth ₹1L');
  });

  it('passes tone through to the underlying status indicator', () => {
    const fixture = setup({ tone: 'danger' });
    const dot = (fixture.nativeElement as HTMLElement).querySelector('.status-indicator__dot');
    expect(dot?.getAttribute('data-tone')).toBe('danger');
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
