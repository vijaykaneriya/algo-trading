import { TestBed } from '@angular/core/testing';

import { RuleBlockCardComponent } from '@features/strategy-builder/components/rule-block-card/rule-block-card.component';
import { ENTRY_RULE_CATALOG } from '@features/strategy-builder/constants/rule-catalog.constants';
import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';

const BLOCK: RuleBlock = { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 9, slowPeriod: 21 } };

function setup(overrides: Partial<RuleBlock> = {}) {
  TestBed.configureTestingModule({ imports: [RuleBlockCardComponent] });
  const fixture = TestBed.createComponent(RuleBlockCardComponent);
  fixture.componentRef.setInput('block', { ...BLOCK, ...overrides });
  fixture.componentRef.setInput('catalog', ENTRY_RULE_CATALOG);
  fixture.detectChanges();
  return fixture;
}

describe('RuleBlockCardComponent', () => {
  it('shows the catalog label and a param summary', () => {
    const fixture = setup();
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('EMA Cross');
    expect(text).toContain('fastPeriod: 9');
  });

  it('falls back to the raw type when the catalog has no matching entry', () => {
    const fixture = setup({ type: 'NOT_IN_CATALOG' });
    expect(fixture.nativeElement.textContent).toContain('NOT_IN_CATALOG');
  });

  it('hides the param summary when collapsed', () => {
    TestBed.configureTestingModule({ imports: [RuleBlockCardComponent] });
    const fixture = TestBed.createComponent(RuleBlockCardComponent);
    fixture.componentRef.setInput('block', BLOCK);
    fixture.componentRef.setInput('catalog', ENTRY_RULE_CATALOG);
    fixture.componentRef.setInput('collapsed', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('fastPeriod: 9');
  });

  it('applies a dimmed style when the block is disabled', () => {
    const fixture = setup({ enabled: false });
    expect(fixture.nativeElement.querySelector('.opacity-50')).toBeTruthy();
  });

  it('emits selectClicked when the card is clicked', () => {
    const fixture = setup();
    let selected = false;
    fixture.componentInstance.selectClicked.subscribe(() => (selected = true));

    (fixture.nativeElement.querySelector('.rule-block-card') as HTMLElement).click();

    expect(selected).toBe(true);
  });

  it('emits deleteClicked without also emitting selectClicked (stopPropagation)', () => {
    const fixture = setup();
    let selected = false;
    let deleted = false;
    fixture.componentInstance.selectClicked.subscribe(() => (selected = true));
    fixture.componentInstance.deleteClicked.subscribe(() => (deleted = true));

    (fixture.nativeElement.querySelector('.text-danger') as HTMLElement).click();

    expect(deleted).toBe(true);
    expect(selected).toBe(false);
  });

  it('emits enabledToggled and collapseToggled', () => {
    const fixture = setup();
    let toggled = false;
    let collapsed = false;
    fixture.componentInstance.enabledToggled.subscribe(() => (toggled = true));
    fixture.componentInstance.collapseToggled.subscribe(() => (collapsed = true));

    const buttons = Array.from(fixture.nativeElement.querySelectorAll('button')) as HTMLButtonElement[];
    buttons.find((b) => b.title === 'Disable')!.click();
    buttons.find((b) => b.title === 'Collapse')!.click();

    expect(toggled).toBe(true);
    expect(collapsed).toBe(true);
  });
});
