import { TestBed } from '@angular/core/testing';
import { DashboardToolbarComponent } from '@features/dashboard/components/dashboard-toolbar/dashboard-toolbar.component';

function setup() {
  TestBed.configureTestingModule({ imports: [DashboardToolbarComponent] });
  const fixture = TestBed.createComponent(DashboardToolbarComponent);
  fixture.detectChanges();
  return fixture;
}

describe('DashboardToolbarComponent', () => {
  it('emits refreshClicked when the Refresh button is pressed', () => {
    const fixture = setup();
    let emitted = false;
    fixture.componentInstance.refreshClicked.subscribe(() => (emitted = true));
    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();
    expect(emitted).toBe(true);
  });

  it('emits autoRefreshToggled with the flipped value when the switch is toggled', () => {
    const fixture = setup();
    fixture.componentRef.setInput('autoRefreshEnabled', true);
    fixture.detectChanges();

    let emittedValue: boolean | undefined;
    fixture.componentInstance.autoRefreshToggled.subscribe((value: boolean) => (emittedValue = value));
    const toggle = fixture.nativeElement.querySelector('#auto-refresh-toggle') as HTMLInputElement;
    toggle.dispatchEvent(new Event('change'));

    expect(emittedValue).toBe(false);
  });

  it('shows the interval selector only when auto-refresh is enabled', () => {
    const enabled = setup();
    enabled.componentRef.setInput('autoRefreshEnabled', true);
    enabled.detectChanges();
    expect(enabled.nativeElement.querySelector('select')).toBeTruthy();

    TestBed.resetTestingModule();
    const disabled = setup();
    disabled.componentRef.setInput('autoRefreshEnabled', false);
    disabled.detectChanges();
    expect(disabled.nativeElement.querySelector('select')).toBeFalsy();
  });

  it('emits intervalChanged with the selected value', () => {
    const fixture = setup();
    fixture.componentRef.setInput('autoRefreshEnabled', true);
    fixture.detectChanges();

    let emittedValue: number | undefined;
    fixture.componentInstance.intervalChanged.subscribe((value: number) => (emittedValue = value));
    const select = fixture.nativeElement.querySelector('select') as HTMLSelectElement;
    select.value = '60000';
    select.dispatchEvent(new Event('change'));

    expect(emittedValue).toBe(60_000);
  });

  it('shows the loading state via RefreshIndicator', () => {
    const fixture = setup();
    fixture.componentRef.setInput('loading', true);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Refreshing');
  });
});
