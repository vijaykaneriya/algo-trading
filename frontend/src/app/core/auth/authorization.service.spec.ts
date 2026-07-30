import { TestBed } from '@angular/core/testing';
import { AuthorizationService } from '@core/auth/authorization.service';
import { UserContextService } from '@core/auth/user-context.service';
import type { AuthUser } from '@core/models/auth-user.model';

const USER: AuthUser = {
  id: '1',
  username: 'jdoe',
  email: 'jdoe@example.com',
  displayName: 'Jane Doe',
  roles: ['trader', 'viewer'],
  permissions: ['reports:view', 'orders:view'],
  preferences: {},
};

describe('AuthorizationService', () => {
  let service: AuthorizationService;
  let userContext: UserContextService;

  beforeEach(() => {
    TestBed.configureTestingModule({});
    service = TestBed.inject(AuthorizationService);
    userContext = TestBed.inject(UserContextService);
    userContext.setUser(USER);
  });

  it('hasRole is true for a role the user has, false otherwise', () => {
    expect(service.hasRole('trader')).toBe(true);
    expect(service.hasRole('administrator')).toBe(false);
  });

  it('hasAnyRole is true if at least one of the given roles matches', () => {
    expect(service.hasAnyRole(['administrator', 'trader'])).toBe(true);
    expect(service.hasAnyRole(['administrator', 'risk-manager'])).toBe(false);
  });

  it('hasAllRoles requires every given role to be present', () => {
    expect(service.hasAllRoles(['trader', 'viewer'])).toBe(true);
    expect(service.hasAllRoles(['trader', 'administrator'])).toBe(false);
  });

  it('hasPermission is true for a permission the user has, false otherwise', () => {
    expect(service.hasPermission('reports:view')).toBe(true);
    expect(service.hasPermission('settings:manage')).toBe(false);
  });

  it('hasAnyPermission / hasAllPermissions mirror the role checks', () => {
    expect(service.hasAnyPermission(['settings:manage', 'orders:view'])).toBe(true);
    expect(service.hasAllPermissions(['reports:view', 'orders:view'])).toBe(true);
    expect(service.hasAllPermissions(['reports:view', 'settings:manage'])).toBe(false);
  });

  it('everything is false once the user context is cleared (logout)', () => {
    userContext.clear();
    expect(service.hasRole('trader')).toBe(false);
    expect(service.hasPermission('reports:view')).toBe(false);
  });
});
