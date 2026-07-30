import { TestBed } from '@angular/core/testing';

import { StrategyListComponent } from '@features/strategy-builder/components/strategy-list/strategy-list.component';
import { toStrategy } from '@features/strategy/models/strategy.model';
import { buildRawStrategy } from '@features/strategy-builder/testing/strategy-builder.testing';

function setup(strategies = [toStrategy(buildRawStrategy())]) {
  TestBed.configureTestingModule({ imports: [StrategyListComponent] });
  const fixture = TestBed.createComponent(StrategyListComponent);
  fixture.componentRef.setInput('strategies', strategies);
  fixture.detectChanges();
  return fixture;
}

describe('StrategyListComponent', () => {
  it('shows the empty state when there are no strategies', () => {
    const fixture = setup([]);
    expect(fixture.nativeElement.textContent).toContain('No strategies yet');
  });

  it('renders one row per strategy', () => {
    const fixture = setup([toStrategy(buildRawStrategy({ name: 'A' })), toStrategy(buildRawStrategy({ name: 'B' }))]);
    expect(fixture.nativeElement.querySelectorAll('tbody tr').length).toBe(2);
  });

  it('emits opened when a builder-authored row is clicked', () => {
    const fixture = setup();
    let opened: string | undefined;
    fixture.componentInstance.opened.subscribe((name) => (opened = name));

    (fixture.nativeElement.querySelector('td.fw-semibold') as HTMLElement).click();

    expect(opened).toBe('MyStrategy');
  });

  it('hides Clone/Delete actions for a non-builder-authored row', () => {
    const fixture = setup([toStrategy(buildRawStrategy({ name: 'Demo', builder_definition: null }))]);
    expect(fixture.nativeElement.querySelector('tbody .btn-group')).toBeFalsy();
    const actionsCell = fixture.nativeElement.querySelector('tbody td:last-child span') as HTMLElement;
    expect(actionsCell.title).toContain('Not authored in the builder');
  });

  it('emits cloneClicked/deleteClicked for a builder-authored row', () => {
    const fixture = setup();
    let cloned: string | undefined;
    let deleted: string | undefined;
    fixture.componentInstance.cloneClicked.subscribe((n) => (cloned = n));
    fixture.componentInstance.deleteClicked.subscribe((n) => (deleted = n));

    (fixture.nativeElement.querySelector('[title="Clone"]') as HTMLElement).click();
    (fixture.nativeElement.querySelector('[title="Delete"]') as HTMLElement).click();

    expect(cloned).toBe('MyStrategy');
    expect(deleted).toBe('MyStrategy');
  });

  it('sorts by name toggling descending then ascending', () => {
    const fixture = setup([toStrategy(buildRawStrategy({ name: 'A' })), toStrategy(buildRawStrategy({ name: 'C' })), toStrategy(buildRawStrategy({ name: 'B' }))]);
    const nameHeader = Array.from(fixture.nativeElement.querySelectorAll('th')).find((th) => (th as HTMLElement).textContent?.includes('Name')) as HTMLElement;

    nameHeader.click();
    fixture.detectChanges();
    let names = Array.from(fixture.nativeElement.querySelectorAll('td.fw-semibold')).map((td) => (td as HTMLElement).textContent?.trim());
    expect(names).toEqual(['C', 'B', 'A']);

    nameHeader.click();
    fixture.detectChanges();
    names = Array.from(fixture.nativeElement.querySelectorAll('td.fw-semibold')).map((td) => (td as HTMLElement).textContent?.trim());
    expect(names).toEqual(['A', 'B', 'C']);
  });
});
