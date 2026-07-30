import { TestBed } from '@angular/core/testing';
import { UserContextService } from '@core/auth/user-context.service';
import type { AuthUser } from '@core/models/auth-user.model';

const USER: AuthUser = {
  id: '1',
  username: 'jdoe',
  email: 'jdoe@example.com',
  displayName: 'Jane Doe',
  roles: ['trader'],
  permissions: ['reports:view'],
  preferences: { theme: 'dark' },
};

describe('UserContextService', () => {
  let service: UserContextService;

  beforeEach(() => {
    TestBed.configureTestingModule({});
    service = TestBed.inject(UserContextService);
  });

  it('starts with no user and isAuthenticated=false', () => {
    expect(service.currentUser()).toBeNull();
    expect(service.isAuthenticated()).toBe(false);
    expect(service.displayName()).toBe('');
    expect(service.roles()).toEqual([]);
    expect(service.permissions()).toEqual([]);
  });

  it('setUser populates every derived signal', () => {
    service.setUser(USER);
    expect(service.isAuthenticated()).toBe(true);
    expect(service.displayName()).toBe('Jane Doe');
    expect(service.username()).toBe('jdoe');
    expect(service.roles()).toEqual(['trader']);
    expect(service.permissions()).toEqual(['reports:view']);
    expect(service.preferences()).toEqual({ theme: 'dark' });
  });

  it('updatePreferences merges into the existing preferences without replacing them', () => {
    service.setUser(USER);
    service.updatePreferences({ locale: 'en-IN' });
    expect(service.preferences()).toEqual({ theme: 'dark', locale: 'en-IN' });
  });

  it('updatePreferences is a no-op when there is no current user', () => {
    service.updatePreferences({ locale: 'en-IN' });
    expect(service.currentUser()).toBeNull();
  });

  it('clear() resets back to unauthenticated', () => {
    service.setUser(USER);
    service.clear();
    expect(service.currentUser()).toBeNull();
    expect(service.isAuthenticated()).toBe(false);
  });
});
