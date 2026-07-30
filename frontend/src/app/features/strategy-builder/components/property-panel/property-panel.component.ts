import { ChangeDetectionStrategy, Component, computed, effect, inject, input, output } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';
import { ENTRY_RULE_CATALOG, CONFIRMATION_RULE_CATALOG, EXIT_RULE_CATALOG, findCatalogEntry, type RuleCatalogEntry } from '@features/strategy-builder/constants/rule-catalog.constants';

const ALL_CATALOGS = [...ENTRY_RULE_CATALOG, ...CONFIRMATION_RULE_CATALOG, ...EXIT_RULE_CATALOG];

/**
 * The selected block's parameter form — fields generated from its rule
 * type's `RuleCatalogEntry.params` schema (`rule-catalog.constants.ts`),
 * never hardcoded per type.
 *
 * Rebuilds its `FormGroup` only when the *selected block itself*
 * changes (`block()?.id` differs from what's currently loaded) — NOT on
 * every keystroke. Every edit here emits `paramsChanged`, which the
 * parent (`StrategyEditorComponent`) folds back into the definition and
 * passes back down as a new `block()` reference for the *same* `id`;
 * rebuilding the FormGroup on that round-trip would destroy and recreate
 * the DOM input on every keystroke, dropping focus/cursor position —
 * the bug this `loadedBlockId` guard exists to prevent.
 */
@Component({
  selector: 'app-property-panel',
  standalone: true,
  imports: [ReactiveFormsModule, EmptyStateComponent, InfoIconComponent],
  templateUrl: './property-panel.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PropertyPanelComponent {
  readonly block = input<RuleBlock | null>(null);

  readonly paramsChanged = output<Record<string, unknown>>();

  private readonly fb = inject(FormBuilder);
  private loadedBlockId: string | null = null;

  protected readonly catalogEntry = computed<RuleCatalogEntry | undefined>(() => {
    const block = this.block();
    return block ? findCatalogEntry(ALL_CATALOGS, block.type) : undefined;
  });

  protected form = this.fb.group({});

  constructor() {
    effect(() => {
      const block = this.block();
      const entry = this.catalogEntry();

      if (!block || !entry) {
        this.loadedBlockId = null;
        return;
      }
      if (block.id === this.loadedBlockId) return; // same block, round-tripped params — do not rebuild

      this.loadedBlockId = block.id;
      const group: Record<string, unknown> = {};
      for (const field of entry.params) {
        group[field.key] = this.fb.control(block.params[field.key] ?? field.defaultValue);
      }
      this.form = this.fb.group(group);
      this.form.valueChanges.subscribe((value) => this.paramsChanged.emit(value as Record<string, unknown>));
    });
  }
}
