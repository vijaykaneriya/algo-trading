import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { authTokenInterceptor } from '@core/interceptors/auth-token.interceptor';
import { TokenService } from '@core/auth/token.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('authTokenInterceptor', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;
  let tokens: TokenService;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideTestAppEnvironment(),
        provideHttpClient(withInterceptors([authTokenInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
    tokens = TestBed.inject(TokenService);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  it('adds no Authorization header when there is no stored token', () => {
    http.get('test').subscribe();
    const req = httpMock.expectOne('test');
    expect(req.request.headers.has('Authorization')).toBe(false);
    req.flush({});
  });

  it('attaches "Authorization: Bearer <token>" when a token is stored', () => {
    tokens.setTokens({ accessToken: 'my-token' }, true);
    http.get('test').subscribe();
    const req = httpMock.expectOne('test');
    expect(req.request.headers.get('Authorization')).toBe('Bearer my-token');
    req.flush({});
  });
});
