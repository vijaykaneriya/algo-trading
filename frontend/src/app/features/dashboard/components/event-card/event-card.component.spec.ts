import { TestBed } from '@angular/core/testing';
import { EventCardComponent } from '@features/dashboard/components/event-card/event-card.component';

function setup(inputs: Partial<{ action: string; entityType: string; actor: string; timestamp: string; tone: string }> = {}) {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({ imports: [EventCardComponent] });
  const fixture = TestBed.createComponent(EventCardComponent);
  fixture.componentRef.setInput('action', inputs.action ?? 'ORDER_PLACED');
  fixture.componentRef.setInput('actor', inputs.actor ?? 'system');
  fixture.componentRef.setInput('timestamp', inputs.timestamp ?? new Date().toISOString());
  if (inputs.entityType) fixture.componentRef.setInput('entityType', inputs.entityType);
  if (inputs.tone) fixture.componentRef.setInput('tone', inputs.tone);
  fixture.detectChanges();
  return fixture;
}

describe('EventCardComponent', () => {
  it('humanizes the action into a readable label', () => {
    const fixture = setup({ action: 'ORDER_PLACED' });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Order Placed');
  });

  it('renders the actor', () => {
    const fixture = setup({ actor: 'jdoe' });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('jdoe');
  });

  it('renders the entity type only when provided', () => {
    const withEntity = setup({ entityType: 'Order' });
    expect((withEntity.nativeElement as HTMLElement).textContent).toContain('Order');

    const withoutEntity = setup();
    // no crash / no stray element when entityType is absent
    expect(withoutEntity.nativeElement.querySelectorAll('.ms-4.ps-1').length).toBe(0);
  });
});
