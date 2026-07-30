import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { errorInterceptor } from '@core/interceptors/error.interceptor';
import { AuthService } from '@core/auth/auth.service';
import { NotificationService } from '@core/services/notification.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('errorInterceptor', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;
  let auth: AuthService;
  let notifications: NotificationService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideTestAppEnvironment(),
        provideRouter([]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
    auth = TestBed.inject(AuthService);
    notifications = TestBed.inject(NotificationService);
  });

  afterEach(() => httpMock.verify());

  it('logs out and does not toast on a 401 from a normal endpoint', () => {
    spyOn(auth, 'logout');
    http.get('trade/open').subscribe({ error: () => void 0 });
    httpMock.expectOne('trade/open').flush('Unauthorized', { status: 401, statusText: 'Unauthorized' });

    expect(auth.logout).toHaveBeenCalledTimes(1);
    expect(notifications.all()).toEqual([]);
  });

  it('does NOT trigger logout for a 401 from auth/login (an inline "bad credentials" case)', () => {
    spyOn(auth, 'logout');
    http.post('auth/login', {}).subscribe({ error: () => void 0 });
    httpMock.expectOne('auth/login').flush('Unauthorized', { status: 401, statusText: 'Unauthorized' });

    expect(auth.logout).not.toHaveBeenCalled();
  });

  it('does NOT trigger logout for a 401 from auth/me (SessionService owns that failure)', () => {
    spyOn(auth, 'logout');
    http.get('auth/me').subscribe({ error: () => void 0 });
    httpMock.expectOne('auth/me').flush('Unauthorized', { status: 401, statusText: 'Unauthorized' });

    expect(auth.logout).not.toHaveBeenCalled();
  });

  it('toasts a friendly message on 403 without logging out', () => {
    spyOn(auth, 'logout');
    http.post('trade/execute', {}).subscribe({ error: () => void 0 });
    httpMock.expectOne('trade/execute').flush('Forbidden', { status: 403, statusText: 'Forbidden' });

    expect(auth.logout).not.toHaveBeenCalled();
    expect(notifications.all().length).toBe(1);
    expect(notifications.all()[0].message).toContain('permission');
  });

  it('still toasts a generic 5xx server error as before', () => {
    http.get('trade/open').subscribe({ error: () => void 0 });
    httpMock.expectOne('trade/open').flush('Server error', { status: 500, statusText: 'Internal Server Error' });

    expect(notifications.all().length).toBe(1);
  });

  it('does not toast a plain 400 validation-style error', () => {
    http.post('trade/open', {}).subscribe({ error: () => void 0 });
    httpMock.expectOne('trade/open').flush({ message: 'Invalid quantity' }, { status: 400, statusText: 'Bad Request' });

    expect(notifications.all()).toEqual([]);
  });
});
