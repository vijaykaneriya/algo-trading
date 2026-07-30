import { ChangeDetectionStrategy, Component, booleanAttribute, computed, effect, input, output, signal } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import { BuilderStatusBadgeComponent } from '@features/strategy-builder/components/builder-status-badge/builder-status-badge.component';
import { StrategyMetadataFormComponent } from '@features/strategy-builder/components/strategy-metadata-form/strategy-metadata-form.component';
import { MarketSelectionFormComponent } from '@features/strategy-builder/components/market-selection-form/market-selection-form.component';
import { StrategyCanvasComponent } from '@features/strategy-builder/components/strategy-canvas/strategy-canvas.component';
import { ValidationPanelComponent } from '@features/strategy-builder/components/validation-panel/validation-panel.component';
import { DeploymentPanelComponent } from '@features/strategy-builder/components/deployment-panel/deployment-panel.component';
import { VersionHistoryPanelComponent } from '@features/strategy-builder/components/version-history-panel/version-history-panel.component';
import { INVALIDATED_ON_EDIT } from '@features/strategy-builder/utils/builder-status.util';
import type { Strategy } from '@features/strategy/models/strategy.model';
import type { IndexUnderlying } from '@features/strategy-builder/models/index-underlying.model';
import type { StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import type { RuleSection, ExitRulesSection } from '@features/strategy-builder/models/rule-block.model';
import type { StrategyValidationResult } from '@features/strategy-builder/models/strategy-validation.model';
import type { StrategyVersion } from '@features/strategy-builder/models/strategy-version.model';

export type EditorTab = 'overview' | 'rules' | 'deploy';

/**
 * The per-strategy editing view — a view-swap within `StrategyBuilderComponent`
 * (the "back to list" button clears the selection), not a separate route,
 * matching this session's established one-flat-route architecture for
 * Decision/Risk/Order Center rather than introducing a new per-item
 * routing pattern for this feature alone.
 *
 * Owns the single source of truth for in-progress edits
 * (`_pendingDefinition`, a signal so `StrategyCanvasComponent`'s inputs
 * re-render reactively after every block add/reorder/param change, not
 * just after a Save Draft round-trip) — every child form/canvas only
 * ever emits a full replacement section upward, never mutates anything
 * itself. Everything under the Deploy & Versions tab is a thin pass-through
 * to `StrategyBuilderComponent` (the page), which owns the actual
 * `StrategyBuilderService`/`VersionService` HTTP calls — this component
 * holds no service dependency of its own, matching the other two tabs.
 */
@Component({
  selector: 'app-strategy-editor',
  standalone: true,
  imports: [
    ButtonComponent,
    BuilderStatusBadgeComponent,
    StrategyMetadataFormComponent,
    MarketSelectionFormComponent,
    StrategyCanvasComponent,
    ValidationPanelComponent,
    DeploymentPanelComponent,
    VersionHistoryPanelComponent,
  ],
  templateUrl: './strategy-editor.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyEditorComponent {
  readonly strategy = input.required<Strategy>();
  readonly definition = input.required<StrategyDefinition>();
  readonly underlyings = input<IndexUnderlying[]>([]);
  readonly saving = input(false, { transform: booleanAttribute });

  readonly validation = input<StrategyValidationResult | null>(null);
  readonly validating = input(false, { transform: booleanAttribute });
  readonly deploymentBusy = input(false, { transform: booleanAttribute });
  readonly versions = input<StrategyVersion[]>([]);
  readonly versionsLoading = input(false, { transform: booleanAttribute });
  readonly versionsBusy = input(false, { transform: booleanAttribute });

  readonly backClicked = output<void>();
  readonly saveClicked = output<StrategyDefinition>();
  readonly tabActivated = output<EditorTab>();
  readonly validateClicked = output<void>();
  readonly markReadyClicked = output<void>();
  readonly publishClicked = output<string | undefined>();
  readonly deployClicked = output<void>();
  readonly pauseClicked = output<void>();
  readonly resumeClicked = output<void>();
  readonly archiveClicked = output<void>();
  readonly createVersionClicked = output<void>();
  readonly restoreClicked = output<string>();
  readonly rollbackClicked = output<string>();

  protected readonly activeTab = signal<EditorTab>('overview');

  private readonly _pendingDefinition = signal<StrategyDefinition | null>(null);
  protected readonly dirty = computed(() => this._pendingDefinition() !== null);
  protected readonly currentDefinition = computed(() => this._pendingDefinition() ?? this.definition());

  protected readonly editingWillResetStatus = computed(() => this.dirty() && INVALIDATED_ON_EDIT.has(this.strategy().builderStatus));

  constructor() {
    // A new `definition()` reference — either a different strategy was
    // selected, or a save round-trip refreshed this same one — always
    // means "start clean," never "keep my stale in-flight edits."
    effect(() => {
      this.definition();
      this._pendingDefinition.set(null);
    });
  }

  protected selectTab(tab: EditorTab): void {
    this.activeTab.set(tab);
    this.tabActivated.emit(tab);
  }

  protected onMetadataChanged(metadata: StrategyDefinition['metadata']): void {
    this.updatePending({ ...this.currentDefinition(), metadata });
  }

  protected onMarketSelectionChanged(marketSelection: StrategyDefinition['marketSelection']): void {
    this.updatePending({ ...this.currentDefinition(), marketSelection });
  }

  protected onEntryRulesChanged(entryRules: RuleSection): void {
    this.updatePending({ ...this.currentDefinition(), entryRules });
  }

  protected onConfirmationRulesChanged(confirmationRules: RuleSection): void {
    this.updatePending({ ...this.currentDefinition(), confirmationRules });
  }

  protected onExitRulesChanged(exitRules: ExitRulesSection): void {
    this.updatePending({ ...this.currentDefinition(), exitRules });
  }

  protected onSaveClicked(): void {
    const pending = this._pendingDefinition();
    if (pending) this.saveClicked.emit(pending);
  }

  private updatePending(next: StrategyDefinition): void {
    this._pendingDefinition.set(next);
  }
}
