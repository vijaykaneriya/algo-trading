import { TestBed } from '@angular/core/testing';

import { BuilderStatusBadgeComponent } from '@features/strategy-builder/components/builder-status-badge/builder-status-badge.component';

function render(status: string) {
  TestBed.configureTestingModule({ imports: [BuilderStatusBadgeComponent] });
  const fixture = TestBed.createComponent(BuilderStatusBadgeComponent);
  fixture.componentRef.setInput('status', status);
  fixture.detectChanges();
  return fixture;
}

describe('BuilderStatusBadgeComponent', () => {
  it('renders the raw status text', () => {
    const fixture = render('DRAFT');
    expect((fixture.nativeElement.textContent as string).trim()).toBe('DRAFT');
  });

  it('uses a success-toned badge for PAPER_TRADING', () => {
    const fixture = render('PAPER_TRADING');
    expect(fixture.nativeElement.querySelector('.text-bg-success')).toBeTruthy();
  });

  it('uses a danger-toned badge for DEPRECATED', () => {
    const fixture = render('DEPRECATED');
    expect(fixture.nativeElement.querySelector('.text-bg-danger')).toBeTruthy();
  });
});
