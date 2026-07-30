import { TestBed } from '@angular/core/testing';
import { FooterComponent } from '@layout/footer/footer.component';
import { provideTestAppEnvironment, TEST_APP_ENVIRONMENT } from '@core/testing/app-environment.testing';

describe('FooterComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [FooterComponent],
      providers: [provideTestAppEnvironment()],
    });
  });

  it('creates', () => {
    const fixture = TestBed.createComponent(FooterComponent);
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('renders the application name, version, and environment label', () => {
    const fixture = TestBed.createComponent(FooterComponent);
    fixture.detectChanges();
    const text: string = fixture.nativeElement.textContent;
    expect(text).toContain(TEST_APP_ENVIRONMENT.appName);
    expect(text).toContain(TEST_APP_ENVIRONMENT.appVersion);
    expect(text).toContain('Development');
  });

  it('shows a build-date placeholder when none is configured', () => {
    const fixture = TestBed.createComponent(FooterComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Build: dev');
  });

  it('shows a connection-status placeholder, since no backend integration exists yet', () => {
    const fixture = TestBed.createComponent(FooterComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Not connected');
  });

  it('includes the current year in the copyright line', () => {
    const fixture = TestBed.createComponent(FooterComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain(String(new Date().getFullYear()));
  });
});
