import { TestBed } from '@angular/core/testing';

import { PropertyPanelComponent } from '@features/strategy-builder/components/property-panel/property-panel.component';
import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';

function setup() {
  TestBed.configureTestingModule({ imports: [PropertyPanelComponent] });
  return TestBed.createComponent(PropertyPanelComponent);
}

describe('PropertyPanelComponent', () => {
  it('shows the empty state when no block is selected', () => {
    const fixture = setup();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('No block selected');
  });

  it('shows an unknown-type message for a type absent from every catalog', () => {
    const fixture = setup();
    fixture.componentRef.setInput('block', { id: 'b1', type: 'NOT_REAL', enabled: true, order: 0, params: {} } satisfies RuleBlock);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain("Unknown rule type 'NOT_REAL'");
  });

  it('renders one field per catalog param, pre-filled from the block', () => {
    const fixture = setup();
    fixture.componentRef.setInput('block', { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 12, slowPeriod: 26 } } satisfies RuleBlock);
    fixture.detectChanges();

    expect((fixture.nativeElement.querySelector('#prop-fastPeriod') as HTMLInputElement).value).toBe('12');
    expect((fixture.nativeElement.querySelector('#prop-slowPeriod') as HTMLInputElement).value).toBe('26');
  });

  it('emits paramsChanged with the full params object on edit', () => {
    const fixture = setup();
    fixture.componentRef.setInput('block', { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 9, slowPeriod: 21 } } satisfies RuleBlock);
    fixture.detectChanges();

    let emitted: Record<string, unknown> | undefined;
    fixture.componentInstance.paramsChanged.subscribe((v) => (emitted = v));

    const input = fixture.nativeElement.querySelector('#prop-fastPeriod') as HTMLInputElement;
    input.value = '15';
    input.dispatchEvent(new Event('input'));

    expect(emitted).toEqual({ fastPeriod: 15, slowPeriod: 21 }); // number input — Angular's NumberValueAccessor parses the DOM string
  });

  it('does not rebuild the form (and drop focus) when the same block id round-trips new params', () => {
    const fixture = setup();
    fixture.componentRef.setInput('block', { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 9, slowPeriod: 21 } } satisfies RuleBlock);
    fixture.detectChanges();

    const formBefore = fixture.componentInstance['form'];

    // Same id, different params — simulates the parent round-tripping this component's own edit back down.
    fixture.componentRef.setInput('block', { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 15, slowPeriod: 21 } } satisfies RuleBlock);
    fixture.detectChanges();

    expect(fixture.componentInstance['form']).toBe(formBefore);
  });

  it('rebuilds the form when a different block is selected', () => {
    const fixture = setup();
    fixture.componentRef.setInput('block', { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 9, slowPeriod: 21 } } satisfies RuleBlock);
    fixture.detectChanges();
    const formBefore = fixture.componentInstance['form'];

    fixture.componentRef.setInput('block', { id: 'b2', type: 'RSI', enabled: true, order: 1, params: { period: 14, threshold: 30 } } satisfies RuleBlock);
    fixture.detectChanges();

    expect(fixture.componentInstance['form']).not.toBe(formBefore);
    expect((fixture.nativeElement.querySelector('#prop-period') as HTMLInputElement).value).toBe('14');
  });
});
