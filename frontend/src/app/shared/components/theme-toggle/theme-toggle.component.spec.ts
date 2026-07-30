import { TestBed } from '@angular/core/testing';
import { ThemeToggleComponent } from '@shared/components/theme-toggle/theme-toggle.component';
import { ThemeService } from '@core/services/theme.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('ThemeToggleComponent', () => {
  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      imports: [ThemeToggleComponent],
      providers: [provideTestAppEnvironment()],
    });
  });

  afterEach(() => localStorage.clear());

  it('creates', () => {
    const fixture = TestBed.createComponent(ThemeToggleComponent);
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('clicking the button cycles the theme mode: light -> dark -> auto -> light', () => {
    const fixture = TestBed.createComponent(ThemeToggleComponent);
    const theme = TestBed.inject(ThemeService);
    theme.setMode('light');
    fixture.detectChanges();

    const button: HTMLButtonElement = fixture.nativeElement.querySelector('button');

    button.click();
    expect(theme.mode()).toBe('dark');

    button.click();
    expect(theme.mode()).toBe('auto');

    button.click();
    expect(theme.mode()).toBe('light');
  });

  it('renders an accessible label reflecting the current mode', () => {
    const fixture = TestBed.createComponent(ThemeToggleComponent);
    const theme = TestBed.inject(ThemeService);
    theme.setMode('dark');
    fixture.detectChanges();

    const button: HTMLButtonElement = fixture.nativeElement.querySelector('button');
    expect(button.getAttribute('aria-label')).toContain('dark');
  });
});
