import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output } from '@angular/core';
import { CdkDrag, CdkDragHandle } from '@angular/cdk/drag-drop';

import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';
import { findCatalogEntry, type RuleCatalogEntry } from '@features/strategy-builder/constants/rule-catalog.constants';

/**
 * One draggable block within a `StrategyCanvasComponent` section —
 * `cdkDrag`'d as a whole, with a dedicated `cdkDragHandle` (the grip
 * icon) so clicking the card body to select it doesn't also start a
 * drag. Collapse/Expand only toggles the param-summary line, never the
 * card's presence in the section — Disable/Enable is the block's own
 * `enabled` flag (still persisted, just excluded from validation's
 * "no entry rule" count... actually validation only checks block
 * *presence*, not `enabled` — a disabled block still "exists" in the
 * section; disabling is a pure authoring convenience, not a backend concept).
 */
@Component({
  selector: 'app-rule-block-card',
  standalone: true,
  imports: [CdkDrag, CdkDragHandle],
  templateUrl: './rule-block-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RuleBlockCardComponent {
  readonly block = input.required<RuleBlock>();
  readonly catalog = input.required<RuleCatalogEntry[]>();
  readonly selected = input(false, { transform: booleanAttribute });
  readonly collapsed = input(false, { transform: booleanAttribute });

  readonly selectClicked = output<void>();
  readonly cloneClicked = output<void>();
  readonly deleteClicked = output<void>();
  readonly enabledToggled = output<void>();
  readonly collapseToggled = output<void>();

  protected readonly catalogEntry = computed<RuleCatalogEntry | undefined>(() => findCatalogEntry(this.catalog(), this.block().type));

  protected readonly paramSummary = computed(() => {
    const params = this.block().params;
    const entries = Object.entries(params ?? {});
    if (entries.length === 0) return '(no parameters)';
    return entries.map(([key, value]) => `${key}: ${value}`).join(', ');
  });
}
