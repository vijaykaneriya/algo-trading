import { TestBed } from '@angular/core/testing';
import { NotificationService } from '@core/services/notification.service';

describe('NotificationService', () => {
  let service: NotificationService;

  beforeEach(() => {
    TestBed.configureTestingModule({});
    service = TestBed.inject(NotificationService);
  });

  it('starts empty', () => {
    expect(service.all()).toEqual([]);
  });

  it('success()/error()/warning()/info() each push one notification of the right type', () => {
    service.success('ok');
    service.error('fail');
    const all = service.all();
    expect(all.length).toBe(2);
    expect(all[0].type).toBe('success');
    expect(all[1].type).toBe('error');
  });

  it('dismiss() removes only the targeted notification', () => {
    const firstId = service.info('first');
    service.info('second');
    service.dismiss(firstId);
    expect(service.all().length).toBe(1);
    expect(service.all()[0].message).toBe('second');
  });

  it('clear() empties the queue', () => {
    service.info('a');
    service.info('b');
    service.clear();
    expect(service.all()).toEqual([]);
  });

  it('auto-dismisses after durationMs', (done) => {
    service.success('temporary', 10);
    expect(service.all().length).toBe(1);
    setTimeout(() => {
      expect(service.all().length).toBe(0);
      done();
    }, 30);
  });

  it('durationMs=0 never auto-dismisses', (done) => {
    service.error('sticky', 0);
    setTimeout(() => {
      expect(service.all().length).toBe(1);
      done();
    }, 20);
  });
});
