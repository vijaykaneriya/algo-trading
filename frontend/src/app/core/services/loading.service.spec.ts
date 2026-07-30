import { TestBed } from '@angular/core/testing';
import { LoadingService } from '@core/services/loading.service';

describe('LoadingService', () => {
  let service: LoadingService;

  beforeEach(() => {
    TestBed.configureTestingModule({});
    service = TestBed.inject(LoadingService);
  });

  it('starts not loading', () => {
    expect(service.isLoading()).toBe(false);
  });

  it('is loading after start()', () => {
    service.start();
    expect(service.isLoading()).toBe(true);
  });

  it('stays loading while a second concurrent request is still in flight', () => {
    service.start();
    service.start();
    service.stop();
    expect(service.isLoading()).toBe(true);
    service.stop();
    expect(service.isLoading()).toBe(false);
  });

  it('never goes negative — an extra stop() is a no-op', () => {
    service.stop();
    service.stop();
    service.start();
    expect(service.isLoading()).toBe(true);
    service.stop();
    expect(service.isLoading()).toBe(false);
  });
});
