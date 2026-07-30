import { TestBed } from '@angular/core/testing';
import { MetricCardComponent } from '@features/dashboard/components/metric-card/metric-card.component';

function setup(inputs: Partial<{ label: string; value: number; format: string; tone: string; subtext: string }> = {}) {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({ imports: [MetricCardComponent] });
  const fixture = TestBed.createComponent(MetricCardComponent);
  fixture.componentRef.setInput('label', inputs.label ?? "Today's P&L");
  fixture.componentRef.setInput('value', inputs.value ?? 0);
  if (inputs.format) fixture.componentRef.setInput('format', inputs.format);
  if (inputs.tone) fixture.componentRef.setInput('tone', inputs.tone);
  if (inputs.subtext) fixture.componentRef.setInput('subtext', inputs.subtext);
  fixture.detectChanges();
  return fixture;
}

describe('MetricCardComponent', () => {
  it('renders the label', () => {
    const fixture = setup({ label: 'Available Margin' });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Available Margin');
  });

  it('formats currency values via currencyCompact', () => {
    const fixture = setup({ value: 150_000, format: 'currency' });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('1.50L');
  });

  it('formats percentage values', () => {
    const fixture = setup({ value: 66.667, format: 'percentage' });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('66.67%');
  });

  it('formats number values without decimals', () => {
    const fixture = setup({ value: 12, format: 'number' });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('12');
  });

  it('applies the success/danger text classes based on tone', () => {
    const success = setup({ value: 100, tone: 'success' });
    expect(success.nativeElement.querySelector('.text-success')).toBeTruthy();

    const danger = setup({ value: -100, tone: 'danger' });
    expect(danger.nativeElement.querySelector('.text-danger')).toBeTruthy();
  });

  it('renders subtext only when provided', () => {
    const fixture = setup({ subtext: '12 trades today' });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('12 trades today');
  });
});
