import { TestBed } from '@angular/core/testing';
import { StorageService } from '@core/services/storage.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('StorageService', () => {
  let service: StorageService;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    TestBed.configureTestingModule({ providers: [provideTestAppEnvironment()] });
    service = TestBed.inject(StorageService);
  });

  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('returns the fallback when nothing is stored', () => {
    expect(service.get('missing-key', 'fallback')).toBe('fallback');
  });

  it('round-trips a value through set/get', () => {
    const stored = { a: 1, b: 'two' };
    service.set('key', stored);
    expect(service.get('key', {} as typeof stored)).toEqual(stored);
  });

  it('removes a value', () => {
    service.set('key', 'value');
    service.remove('key');
    expect(service.get('key', 'fallback')).toBe('fallback');
  });

  it('falls back gracefully on corrupted JSON instead of throwing', () => {
    localStorage.setItem('bad-key', '{not valid json');
    expect(() => service.get('bad-key', 'fallback')).not.toThrow();
    expect(service.get('bad-key', 'fallback')).toBe('fallback');
  });

  it('writes to sessionStorage (not localStorage) when persistent=false', () => {
    service.set('session-key', 'value', false);
    expect(sessionStorage.getItem('session-key')).toBe('"value"');
    expect(localStorage.getItem('session-key')).toBeNull();
    expect(service.get('session-key', 'fallback', false)).toBe('value');
  });

  it('removeFromBoth clears the key from localStorage and sessionStorage', () => {
    service.set('dual-key', 'a', true);
    service.set('dual-key', 'b', false);
    service.removeFromBoth('dual-key');
    expect(service.get('dual-key', 'fallback', true)).toBe('fallback');
    expect(service.get('dual-key', 'fallback', false)).toBe('fallback');
  });
});
