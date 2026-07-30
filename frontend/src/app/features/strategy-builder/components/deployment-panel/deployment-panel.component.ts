import { ChangeDetectionStrategy, Component, booleanAttribute, computed, inject, input, output, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule } from '@angular/forms';

import { ButtonComponent } from '@shared/components/button/button.component';
import { ConfirmDialogComponent } from '@shared/components/confirm-dialog/confirm-dialog.component';
import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import type { Strategy } from '@features/strategy/models/strategy.model';

type PendingAction = 'deploy' | 'archive' | null;

/**
 * Publish/Deploy/Pause/Resume/Archive — button availability mirrors the
 * backend's own `_BUILDER_TRANSITIONS` table (`strategy_registry_service.py`)
 * exactly, so this is a UX nicety (don't show a button that would just
 * 400), never an authority boundary; every click still goes through the
 * real backend call, which can still reject it.
 *
 * Deploy and Archive are confirm-gated (real, consequential state
 * changes — Deploy flips the actual `StrategyStatus` via the existing
 * `enable()`, Archive can stop a running one) — same discipline as Order
 * Center's Cancel and Risk Center's config save. Mark Ready/Publish/
 * Pause/Resume are one-click, matching Order Center's own un-gated
 * Pause/Resume.
 */
@Component({
  selector: 'app-deployment-panel',
  standalone: true,
  imports: [ButtonComponent, ConfirmDialogComponent, ReactiveFormsModule, InfoIconComponent],
  templateUrl: './deployment-panel.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DeploymentPanelComponent {
  readonly strategy = input.required<Strategy>();
  readonly busy = input(false, { transform: booleanAttribute });

  readonly markReadyClicked = output<void>();
  readonly publishClicked = output<string | undefined>();
  readonly deployClicked = output<void>();
  readonly pauseClicked = output<void>();
  readonly resumeClicked = output<void>();
  readonly archiveClicked = output<void>();

  private readonly fb = inject(NonNullableFormBuilder);
  protected readonly changeNote = this.fb.control('');

  protected readonly pendingAction = signal<PendingAction>(null);

  protected readonly canMarkReady = computed(() => this.strategy().builderStatus === 'VALIDATED');
  protected readonly canPublish = computed(() => ['VALIDATED', 'READY', 'PUBLISHED'].includes(this.strategy().builderStatus));
  protected readonly canDeploy = computed(() => this.strategy().builderStatus === 'PUBLISHED');
  protected readonly canPause = computed(() => this.strategy().builderStatus === 'PAPER_TRADING');
  protected readonly canResume = computed(() => this.strategy().builderStatus === 'PAUSED');
  protected readonly canArchive = computed(() => this.strategy().builderStatus !== 'ARCHIVED');

  protected readonly confirmTitle = computed(() => (this.pendingAction() === 'deploy' ? 'Deploy to Paper?' : 'Archive this strategy?'));
  protected readonly confirmMessage = computed(() => {
    const s = this.strategy();
    if (this.pendingAction() === 'deploy') {
      return `Sends a real request to enable '${s.name}' (the same action the existing Strategy Management page's Enable button performs). ${
        s.isRegistered
          ? 'A matching backend class is registered, so this will actually start generating signals.'
          : "No backend class is registered for this strategy, so it will NOT generate real signals yet — only the status will change."
      }`;
    }
    return `Archives '${s.name}'${s.status === 'RUNNING' || s.status === 'PAUSED' ? ' and disables it if currently running or paused' : ''}. This can be reversed by editing and republishing.`;
  });

  protected onPublish(): void {
    const note = this.changeNote.value.trim();
    this.publishClicked.emit(note.length > 0 ? note : undefined);
    this.changeNote.setValue('');
  }

  protected onDeployClicked(): void {
    this.pendingAction.set('deploy');
  }

  protected onArchiveClicked(): void {
    this.pendingAction.set('archive');
  }

  protected onConfirmed(): void {
    const action = this.pendingAction();
    this.pendingAction.set(null);
    if (action === 'deploy') this.deployClicked.emit();
    else if (action === 'archive') this.archiveClicked.emit();
  }

  protected onCancelled(): void {
    this.pendingAction.set(null);
  }
}
