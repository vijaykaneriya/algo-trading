import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { UserMenuComponent } from '@shared/components/user-menu/user-menu.component';
import { AuthService } from '@core/auth/auth.service';
import { UserContextService } from '@core/auth/user-context.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup() {
  TestBed.configureTestingModule({
    imports: [UserMenuComponent],
    providers: [provideTestAppEnvironment(), provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
  });
  const fixture = TestBed.createComponent(UserMenuComponent);
  fixture.detectChanges();
  return fixture;
}

describe('UserMenuComponent', () => {
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('renders a closed menu button and no dropdown panel initially', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('button[aria-label="User menu"]')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('[role="menu"]')).toBeFalsy();
  });

  it('opens the dropdown on click, showing the current user\'s name', () => {
    const fixture = setup();
    TestBed.inject(UserContextService).setUser({
      id: '1',
      username: 'jdoe',
      email: 'jdoe@example.com',
      displayName: 'Jane Doe',
      roles: [],
      permissions: [],
      preferences: {},
    });
    fixture.detectChanges();

    (fixture.nativeElement.querySelector('button[aria-label="User menu"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    const panel = fixture.nativeElement.querySelector('[role="menu"]');
    expect(panel).toBeTruthy();
    expect(panel.textContent).toContain('Jane Doe');
  });

  it('clicking "Log out" calls AuthService.logout() and closes the menu', () => {
    const fixture = setup();
    const auth = TestBed.inject(AuthService);
    spyOn(auth, 'logout');

    (fixture.nativeElement.querySelector('button[aria-label="User menu"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('[role="menuitem"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(auth.logout).toHaveBeenCalledTimes(1);
    expect(fixture.nativeElement.querySelector('[role="menu"]')).toBeFalsy();
  });

  it('closes the dropdown on an outside click', () => {
    const fixture = setup();
    (fixture.nativeElement.querySelector('button[aria-label="User menu"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="menu"]')).toBeTruthy();

    document.body.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('[role="menu"]')).toBeFalsy();
  });
});
