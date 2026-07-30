import { ChangeDetectionStrategy, Component, booleanAttribute, computed, inject, input, output, signal } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import { ConfirmDialogComponent } from '@shared/components/confirm-dialog/confirm-dialog.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';

import { VersionService, type VersionDiffEntry } from '@features/strategy-builder/services/version.service';
import type { StrategyVersion } from '@features/strategy-builder/models/strategy-version.model';

type PendingAction = { kind: 'restore' | 'rollback'; version: string } | null;

/**
 * Lists every published version (each row already carries its full
 * `definitionSnapshot` — `GET .../versions` returns the same
 * `StrategyVersionResponse` shape as every other version endpoint, so
 * Compare needs no extra fetch). Restore/Rollback are confirm-gated —
 * both overwrite the current in-progress definition, the same
 * "irreversible from here" stakes as Order Center's Cancel.
 */
@Component({
  selector: 'app-version-history-panel',
  standalone: true,
  imports: [ButtonComponent, ConfirmDialogComponent, EmptyStateComponent, InfoIconComponent, RelativeTimePipe],
  templateUrl: './version-history-panel.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VersionHistoryPanelComponent {
  readonly versions = input<StrategyVersion[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly busy = input(false, { transform: booleanAttribute });

  readonly createVersionClicked = output<void>();
  readonly restoreClicked = output<string>();
  readonly rollbackClicked = output<string>();

  private readonly versionService = inject(VersionService);

  protected readonly compareSelection = signal<string[]>([]);
  protected readonly pendingAction = signal<PendingAction>(null);

  protected readonly diffEntries = computed<VersionDiffEntry[] | null>(() => {
    const [a, b] = this.compareSelection();
    if (!a || !b) return null;
    const versionA = this.versions().find((v) => v.version === a);
    const versionB = this.versions().find((v) => v.version === b);
    if (!versionA || !versionB) return null;
    return this.versionService.diff(versionA.definitionSnapshot, versionB.definitionSnapshot);
  });

  protected toggleCompare(version: string): void {
    this.compareSelection.update((current) => {
      if (current.includes(version)) return current.filter((v) => v !== version);
      if (current.length >= 2) return [current[1], version]; // keep it a rolling window of 2
      return [...current, version];
    });
  }

  protected isSelectedForCompare(version: string): boolean {
    return this.compareSelection().includes(version);
  }

  protected onRestoreClicked(version: string): void {
    this.pendingAction.set({ kind: 'restore', version });
  }

  protected onRollbackClicked(version: string): void {
    this.pendingAction.set({ kind: 'rollback', version });
  }

  protected onConfirmed(): void {
    const action = this.pendingAction();
    this.pendingAction.set(null);
    if (!action) return;
    if (action.kind === 'restore') this.restoreClicked.emit(action.version);
    else this.rollbackClicked.emit(action.version);
  }

  protected onCancelled(): void {
    this.pendingAction.set(null);
  }
}
