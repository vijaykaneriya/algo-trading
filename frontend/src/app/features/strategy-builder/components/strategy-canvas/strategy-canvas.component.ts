import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { CdkDropList, moveItemInArray, type CdkDragDrop } from '@angular/cdk/drag-drop';

import { RuleBlockCardComponent } from '@features/strategy-builder/components/rule-block-card/rule-block-card.component';
import { BlockPaletteComponent } from '@features/strategy-builder/components/block-palette/block-palette.component';
import { PropertyPanelComponent } from '@features/strategy-builder/components/property-panel/property-panel.component';
import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import { ENTRY_RULE_CATALOG, CONFIRMATION_RULE_CATALOG, EXIT_RULE_CATALOG, findCatalogEntry } from '@features/strategy-builder/constants/rule-catalog.constants';
import { createRuleBlock, reorderBlocks } from '@features/strategy-builder/utils/strategy-definition.util';
import type { RuleBlock, RuleCombinator, RuleSection, ExitRulesSection } from '@features/strategy-builder/models/rule-block.model';

type SectionKey = 'entry' | 'confirmation' | 'exit';

/**
 * The visual builder — a linear, grouped block-list pipeline (Entry →
 * Confirmation → Exit), each section its own `cdkDropList` for real
 * drag-and-drop reordering, per this step's approved scope (a freeform
 * node-graph canvas with drawn connector lines was explicitly ruled out
 * as a materially larger, different engineering effort). Owns block
 * selection and collapse state locally (pure UI state, never persisted);
 * every actual definition edit is emitted upward immediately — this
 * component holds no "unsaved changes" of its own, `StrategyEditorComponent`
 * does (see its own docstring).
 */
@Component({
  selector: 'app-strategy-canvas',
  standalone: true,
  imports: [CdkDropList, RuleBlockCardComponent, BlockPaletteComponent, PropertyPanelComponent, InfoIconComponent],
  templateUrl: './strategy-canvas.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyCanvasComponent {
  readonly entryRules = input.required<RuleSection>();
  readonly confirmationRules = input.required<RuleSection>();
  readonly exitRules = input.required<ExitRulesSection>();

  readonly entryRulesChanged = output<RuleSection>();
  readonly confirmationRulesChanged = output<RuleSection>();
  readonly exitRulesChanged = output<ExitRulesSection>();

  protected readonly entryCatalog = ENTRY_RULE_CATALOG;
  protected readonly confirmationCatalog = CONFIRMATION_RULE_CATALOG;
  protected readonly exitCatalog = EXIT_RULE_CATALOG;

  private readonly _selection = signal<{ section: SectionKey; id: string } | null>(null);
  private readonly _collapsedIds = signal<ReadonlySet<string>>(new Set());

  protected readonly selectedBlock = computed<RuleBlock | null>(() => {
    const selection = this._selection();
    if (!selection) return null;
    return this.blocksFor(selection.section).find((b) => b.id === selection.id) ?? null;
  });

  protected isCollapsed(blockId: string): boolean {
    return this._collapsedIds().has(blockId);
  }

  protected onSelect(section: SectionKey, blockId: string): void {
    this._selection.set({ section, id: blockId });
  }

  protected onSelectedParamsChanged(params: Record<string, unknown>): void {
    const selection = this._selection();
    if (selection) this.onParamsChanged(selection.section, selection.id, params);
  }

  protected onCollapseToggle(blockId: string): void {
    this._collapsedIds.update((current) => {
      const next = new Set(current);
      if (next.has(blockId)) next.delete(blockId);
      else next.add(blockId);
      return next;
    });
  }

  protected onAddBlock(section: SectionKey, type: string): void {
    const catalog = this.catalogFor(section);
    const entry = findCatalogEntry(catalog, type);
    if (!entry) return;
    const blocks = this.blocksFor(section);
    const block = createRuleBlock(entry, blocks);
    this.emitBlocks(section, [...blocks, block]);
    this._selection.set({ section, id: block.id });
  }

  protected onClone(section: SectionKey, blockId: string): void {
    const blocks = this.blocksFor(section);
    const source = blocks.find((b) => b.id === blockId);
    if (!source) return;
    const clone: RuleBlock = { ...source, id: crypto.randomUUID(), order: blocks.length };
    this.emitBlocks(section, [...blocks, clone]);
  }

  protected onDelete(section: SectionKey, blockId: string): void {
    const remaining = reorderBlocks(this.blocksFor(section).filter((b) => b.id !== blockId));
    this.emitBlocks(section, remaining);
    const selection = this._selection();
    if (selection?.section === section && selection.id === blockId) this._selection.set(null);
  }

  protected onToggleEnabled(section: SectionKey, blockId: string): void {
    const blocks = this.blocksFor(section).map((b) => (b.id === blockId ? { ...b, enabled: !b.enabled } : b));
    this.emitBlocks(section, blocks);
  }

  private onParamsChanged(section: SectionKey, blockId: string, params: Record<string, unknown>): void {
    const blocks = this.blocksFor(section).map((b) => (b.id === blockId ? { ...b, params } : b));
    this.emitBlocks(section, blocks);
  }

  protected onDrop(section: SectionKey, event: CdkDragDrop<RuleBlock[]>): void {
    const blocks = [...this.blocksFor(section)];
    moveItemInArray(blocks, event.previousIndex, event.currentIndex);
    this.emitBlocks(section, reorderBlocks(blocks));
  }

  protected onOperatorChanged(section: 'entry' | 'confirmation', operator: RuleCombinator): void {
    if (section === 'entry') this.entryRulesChanged.emit({ ...this.entryRules(), operator });
    else this.confirmationRulesChanged.emit({ ...this.confirmationRules(), operator });
  }

  private catalogFor(section: SectionKey) {
    if (section === 'entry') return this.entryCatalog;
    if (section === 'confirmation') return this.confirmationCatalog;
    return this.exitCatalog;
  }

  private blocksFor(section: SectionKey): RuleBlock[] {
    if (section === 'entry') return this.entryRules().blocks;
    if (section === 'confirmation') return this.confirmationRules().blocks;
    return this.exitRules().blocks;
  }

  private emitBlocks(section: SectionKey, blocks: RuleBlock[]): void {
    if (section === 'entry') this.entryRulesChanged.emit({ ...this.entryRules(), blocks });
    else if (section === 'confirmation') this.confirmationRulesChanged.emit({ ...this.confirmationRules(), blocks });
    else this.exitRulesChanged.emit({ blocks });
  }
}
