import { ChangeDetectionStrategy, Component, input, output, signal } from '@angular/core';

import type { RuleCatalogEntry } from '@features/strategy-builder/constants/rule-catalog.constants';

/**
 * The source of new rule blocks for one canvas section — click-to-add,
 * not drag-from-palette. Reordering within a section uses real CDK
 * drag-and-drop (`RuleBlockCardComponent`); dragging a *new* block in
 * from a second, cross-connected `cdkDropList` was considered but
 * rejected as materially more complex for no real gain over a click —
 * the palette itself has no ordering to preserve.
 *
 * The dropdown open/close state is a plain signal, not Bootstrap's
 * `data-bs-toggle` — this app never loads Bootstrap's JS bundle (see
 * `ConfirmDialogComponent`'s own docstring), only its CSS, so a
 * `data-bs-*` attribute alone would silently do nothing.
 */
@Component({
  selector: 'app-block-palette',
  standalone: true,
  templateUrl: './block-palette.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BlockPaletteComponent {
  readonly catalog = input.required<RuleCatalogEntry[]>();

  readonly blockTypeSelected = output<string>();

  protected readonly open = signal(false);

  protected toggle(): void {
    this.open.update((v) => !v);
  }

  protected select(type: string): void {
    this.open.set(false);
    this.blockTypeSelected.emit(type);
  }
}
