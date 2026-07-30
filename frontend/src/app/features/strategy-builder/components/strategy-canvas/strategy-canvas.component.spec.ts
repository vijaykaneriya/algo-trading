import { TestBed } from '@angular/core/testing';
import type { CdkDragDrop } from '@angular/cdk/drag-drop';

import { StrategyCanvasComponent } from '@features/strategy-builder/components/strategy-canvas/strategy-canvas.component';
import { emptyStrategyDefinition } from '@features/strategy-builder/utils/strategy-definition.util';
import type { RuleBlock, RuleSection, ExitRulesSection } from '@features/strategy-builder/models/rule-block.model';

function block(overrides: Partial<RuleBlock> = {}): RuleBlock {
  return { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 9 }, ...overrides };
}

function setup() {
  const definition = emptyStrategyDefinition();
  TestBed.configureTestingModule({ imports: [StrategyCanvasComponent] });
  const fixture = TestBed.createComponent(StrategyCanvasComponent);
  fixture.componentRef.setInput('entryRules', definition.entryRules);
  fixture.componentRef.setInput('confirmationRules', definition.confirmationRules);
  fixture.componentRef.setInput('exitRules', definition.exitRules);
  fixture.detectChanges();
  return fixture;
}

describe('StrategyCanvasComponent', () => {
  it('renders the empty-section hints for all three sections', () => {
    const fixture = setup();
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('No entry rules yet');
    expect(text).toContain('No confirmation rules');
    expect(text).toContain('No exit rules yet');
  });

  it('onAddBlock appends a new block to the section and emits the updated section', () => {
    const fixture = setup();
    let emitted: RuleSection | undefined;
    fixture.componentInstance.entryRulesChanged.subscribe((v) => (emitted = v));

    fixture.componentInstance['onAddBlock']('entry', 'EMA_CROSS');

    expect(emitted?.blocks.length).toBe(1);
    expect(emitted?.blocks[0].type).toBe('EMA_CROSS');
  });

  it('onAddBlock auto-selects the new block', () => {
    const fixture = setup();
    let emitted: ExitRulesSection | undefined;
    fixture.componentInstance.exitRulesChanged.subscribe((v) => (emitted = v));

    fixture.componentInstance['onAddBlock']('exit', 'FIXED_TARGET');
    // Reflect the emission back down, same as the real parent (StrategyEditorComponent) would.
    fixture.componentRef.setInput('exitRules', emitted!);
    fixture.detectChanges();

    expect(fixture.componentInstance['selectedBlock']()?.id).toBe(emitted!.blocks[0].id);
  });

  it('onClone copies a block with a new id, appended to the section', () => {
    const fixture = setup();
    fixture.componentRef.setInput('entryRules', { operator: 'AND', blocks: [block()] } satisfies RuleSection);
    fixture.detectChanges();

    let emitted: RuleSection | undefined;
    fixture.componentInstance.entryRulesChanged.subscribe((v) => (emitted = v));
    fixture.componentInstance['onClone']('entry', 'b1');

    expect(emitted?.blocks.length).toBe(2);
    expect(emitted?.blocks[1].id).not.toBe('b1');
    expect(emitted?.blocks[1].type).toBe('EMA_CROSS');
  });

  it('onDelete removes the block and reindexes order', () => {
    const fixture = setup();
    fixture.componentRef.setInput('entryRules', { operator: 'AND', blocks: [block({ id: 'a', order: 0 }), block({ id: 'b', order: 1 })] } satisfies RuleSection);
    fixture.detectChanges();

    let emitted: RuleSection | undefined;
    fixture.componentInstance.entryRulesChanged.subscribe((v) => (emitted = v));
    fixture.componentInstance['onDelete']('entry', 'a');

    expect(emitted?.blocks.map((b) => b.id)).toEqual(['b']);
    expect(emitted?.blocks[0].order).toBe(0);
  });

  it('onDelete clears the selection if the deleted block was selected', () => {
    const fixture = setup();
    fixture.componentRef.setInput('entryRules', { operator: 'AND', blocks: [block()] } satisfies RuleSection);
    fixture.detectChanges();
    fixture.componentInstance['onSelect']('entry', 'b1');

    fixture.componentInstance['onDelete']('entry', 'b1');

    expect(fixture.componentInstance['selectedBlock']()).toBeNull();
  });

  it('onToggleEnabled flips only the targeted block', () => {
    const fixture = setup();
    fixture.componentRef.setInput('entryRules', { operator: 'AND', blocks: [block({ id: 'a', enabled: true }), block({ id: 'b', enabled: true })] } satisfies RuleSection);
    fixture.detectChanges();

    let emitted: RuleSection | undefined;
    fixture.componentInstance.entryRulesChanged.subscribe((v) => (emitted = v));
    fixture.componentInstance['onToggleEnabled']('entry', 'a');

    expect(emitted?.blocks.find((b) => b.id === 'a')?.enabled).toBe(false);
    expect(emitted?.blocks.find((b) => b.id === 'b')?.enabled).toBe(true);
  });

  it('onDrop reorders blocks within a section', () => {
    const fixture = setup();
    fixture.componentRef.setInput('entryRules', { operator: 'AND', blocks: [block({ id: 'a', order: 0 }), block({ id: 'b', order: 1 })] } satisfies RuleSection);
    fixture.detectChanges();

    let emitted: RuleSection | undefined;
    fixture.componentInstance.entryRulesChanged.subscribe((v) => (emitted = v));
    fixture.componentInstance['onDrop']('entry', { previousIndex: 0, currentIndex: 1 } as CdkDragDrop<RuleBlock[]>);

    expect(emitted?.blocks.map((b) => b.id)).toEqual(['b', 'a']);
    expect(emitted?.blocks.map((b) => b.order)).toEqual([0, 1]);
  });

  it('onOperatorChanged updates only the targeted section', () => {
    const fixture = setup();
    let emitted: RuleSection | undefined;
    fixture.componentInstance.entryRulesChanged.subscribe((v) => (emitted = v));

    fixture.componentInstance['onOperatorChanged']('entry', 'OR');

    expect(emitted?.operator).toBe('OR');
  });

  it('onSelectedParamsChanged routes params to the currently selected block', () => {
    const fixture = setup();
    fixture.componentRef.setInput('exitRules', { blocks: [block({ id: 'x', type: 'FIXED_TARGET', params: { percent: 2 } })] } satisfies ExitRulesSection);
    fixture.detectChanges();
    fixture.componentInstance['onSelect']('exit', 'x');

    let emitted: ExitRulesSection | undefined;
    fixture.componentInstance.exitRulesChanged.subscribe((v) => (emitted = v));
    fixture.componentInstance['onSelectedParamsChanged']({ percent: 5 });

    expect(emitted?.blocks[0].params).toEqual({ percent: 5 });
  });

  it('collapse toggling is per-block and independent across blocks', () => {
    const fixture = setup();
    fixture.componentInstance['onCollapseToggle']('a');
    expect(fixture.componentInstance['isCollapsed']('a')).toBe(true);
    expect(fixture.componentInstance['isCollapsed']('b')).toBe(false);

    fixture.componentInstance['onCollapseToggle']('a');
    expect(fixture.componentInstance['isCollapsed']('a')).toBe(false);
  });
});
