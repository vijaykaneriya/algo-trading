import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of, throwError } from 'rxjs';
import { LoginComponent } from '@features/auth/login/login.component';
import { AuthService } from '@core/auth/auth.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { LoginCredentials } from '@core/models/login-credentials.model';
import type { ApiError } from '@core/models/api-error.model';

class FakeAuthService {
  readonly loading = signal(false);
  readonly loginSpy = jasmine.createSpy('login');

  login(credentials: LoginCredentials) {
    return this.loginSpy(credentials);
  }
}

@Component({ standalone: true, imports: [LoginComponent], template: `<app-login [redirectTo]="redirectTo" />` })
class HostComponent {
  redirectTo: string | undefined;
}

function setup() {
  TestBed.configureTestingModule({
    imports: [HostComponent],
    providers: [provideTestAppEnvironment(), provideRouter([]), { provide: AuthService, useClass: FakeAuthService }],
  });
  const fixture = TestBed.createComponent(HostComponent);
  fixture.detectChanges();
  return fixture;
}

describe('LoginComponent', () => {
  it('renders username, password, remember-me, and a submit button', () => {
    const fixture = setup();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('#usernameOrEmail')).toBeTruthy();
    expect(el.querySelector('#password')).toBeTruthy();
    expect(el.querySelector('#rememberMe')).toBeTruthy();
    expect(el.querySelector('button[type="submit"]')).toBeTruthy();
  });

  it('shows a required-field validation message only after the field is touched', () => {
    const fixture = setup();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('#usernameOrEmail-error')).toBeFalsy();

    const input = el.querySelector('#usernameOrEmail') as HTMLInputElement;
    input.dispatchEvent(new Event('blur'));
    fixture.detectChanges();

    expect(el.querySelector('#usernameOrEmail-error')?.textContent).toContain('required');
  });

  it('does not call AuthService.login when the form is invalid', () => {
    const fixture = setup();
    const auth = TestBed.inject(AuthService) as unknown as FakeAuthService;
    const form = fixture.nativeElement.querySelector('form') as HTMLFormElement;
    form.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    expect(auth.loginSpy).not.toHaveBeenCalled();
  });

  it('submits valid credentials and navigates to redirectTo on success', () => {
    const fixture = setup();
    fixture.componentInstance.redirectTo = '/reports';
    fixture.detectChanges();

    const auth = TestBed.inject(AuthService) as unknown as FakeAuthService;
    auth.loginSpy.and.returnValue(of(void 0));
    const router = TestBed.inject(Router);
    const navigateSpy = spyOn(router, 'navigate').and.callThrough();

    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('#usernameOrEmail') as HTMLInputElement).value = 'jdoe';
    (el.querySelector('#usernameOrEmail') as HTMLInputElement).dispatchEvent(new Event('input'));
    (el.querySelector('#password') as HTMLInputElement).value = 'hunter22';
    (el.querySelector('#password') as HTMLInputElement).dispatchEvent(new Event('input'));
    fixture.detectChanges();

    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    expect(auth.loginSpy).toHaveBeenCalledWith({ usernameOrEmail: 'jdoe', password: 'hunter22', rememberMe: true });
    expect(navigateSpy).toHaveBeenCalledWith(['/reports'], jasmine.any(Object));
  });

  it('shows a friendly inline error and does not navigate on invalid credentials', () => {
    const fixture = setup();
    const auth = TestBed.inject(AuthService) as unknown as FakeAuthService;
    const apiError: ApiError = { status: 401, message: 'Unauthorized', timestamp: new Date().toISOString() };
    auth.loginSpy.and.returnValue(throwError(() => apiError));
    const router = TestBed.inject(Router);
    const navigateSpy = spyOn(router, 'navigate');

    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('#usernameOrEmail') as HTMLInputElement).value = 'jdoe';
    (el.querySelector('#usernameOrEmail') as HTMLInputElement).dispatchEvent(new Event('input'));
    (el.querySelector('#password') as HTMLInputElement).value = 'wrongpass';
    (el.querySelector('#password') as HTMLInputElement).dispatchEvent(new Event('input'));
    fixture.detectChanges();

    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    expect(el.querySelector('.alert-danger')?.textContent).toContain('Incorrect username/email or password');
    expect(navigateSpy).not.toHaveBeenCalled();
  });

  it('toggles the password field between password and text on the show/hide button', () => {
    const fixture = setup();
    const el = fixture.nativeElement as HTMLElement;
    const passwordInput = el.querySelector('#password') as HTMLInputElement;
    const toggleButton = el.querySelector('.input-group button') as HTMLButtonElement;

    expect(passwordInput.type).toBe('password');
    toggleButton.click();
    fixture.detectChanges();
    expect(passwordInput.type).toBe('text');
    toggleButton.click();
    fixture.detectChanges();
    expect(passwordInput.type).toBe('password');
  });

  it('disables the submit button while AuthService reports loading, even with a valid form', () => {
    const fixture = setup();
    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('#usernameOrEmail') as HTMLInputElement).value = 'jdoe';
    (el.querySelector('#usernameOrEmail') as HTMLInputElement).dispatchEvent(new Event('input'));
    (el.querySelector('#password') as HTMLInputElement).value = 'hunter22';
    (el.querySelector('#password') as HTMLInputElement).dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const submitButton = el.querySelector('button[type="submit"]') as HTMLButtonElement;
    expect(submitButton.disabled).toBe(false);

    const auth = TestBed.inject(AuthService) as unknown as FakeAuthService;
    auth.loading.set(true);
    fixture.detectChanges();
    expect(submitButton.disabled).toBe(true);
  });
});
