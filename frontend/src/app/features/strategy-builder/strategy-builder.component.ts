import type { OnInit } from '@angular/core';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';

import { PageContainerComponent } from '@shared/components/page-container/page-container.component';
import { ButtonComponent } from '@shared/components/button/button.component';
import { ConfirmDialogComponent } from '@shared/components/confirm-dialog/confirm-dialog.component';

import { StrategyListComponent } from '@features/strategy-builder/components/strategy-list/strategy-list.component';
import { StrategyEditorComponent, type EditorTab } from '@features/strategy-builder/components/strategy-editor/strategy-editor.component';
import { CreateStrategyDialogComponent, type CreateStrategyFormValue } from '@features/strategy-builder/components/create-strategy-dialog/create-strategy-dialog.component';
import { CloneStrategyDialogComponent } from '@features/strategy-builder/components/clone-strategy-dialog/clone-strategy-dialog.component';
import { StrategyBuilderService } from '@features/strategy-builder/services/strategy-builder.service';
import { VersionService } from '@features/strategy-builder/services/version.service';
import { emptyStrategyDefinition } from '@features/strategy-builder/utils/strategy-definition.util';
import type { StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import type { StrategyVersion } from '@features/strategy-builder/models/strategy-version.model';

/**
 * Page shell — an editor/deployment console over the Strategy Engine,
 * never a trading engine itself (see this feature's README). Holds no
 * business logic: wires user actions to `StrategyBuilderService`/
 * `VersionService` and composes the list/editor view-swap plus the CRUD
 * and version-history dialogs. Owns `versions`/`versionsLoading` here
 * (not in `StrategyEditorComponent`) since they're `VersionService`
 * state, fetched lazily on first Deploy & Versions tab activation —
 * same lazy-tab pattern as Order/Risk/Decision Center's own Audit tabs.
 */
@Component({
  selector: 'app-strategy-builder',
  standalone: true,
  imports: [
    PageContainerComponent,
    ButtonComponent,
    ConfirmDialogComponent,
    StrategyListComponent,
    StrategyEditorComponent,
    CreateStrategyDialogComponent,
    CloneStrategyDialogComponent,
  ],
  providers: [StrategyBuilderService, VersionService],
  templateUrl: './strategy-builder.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyBuilderComponent implements OnInit {
  protected readonly service = inject(StrategyBuilderService);
  private readonly versionService = inject(VersionService);

  protected readonly createDialogVisible = signal(false);
  protected readonly creating = signal(false);

  protected readonly cloneDialogSource = signal<string | null>(null);
  protected readonly cloning = signal(false);

  protected readonly deleteTarget = signal<string | null>(null);
  protected readonly deleting = signal(false);
  protected readonly deleteMessage = computed(() => {
    const name = this.deleteTarget();
    return name ? `This soft-deletes '${name}'. It will no longer appear in this list. This cannot be undone from here.` : '';
  });

  protected readonly saving = signal(false);
  protected readonly deploymentBusy = signal(false);

  protected readonly versions = signal<StrategyVersion[]>([]);
  protected readonly versionsLoading = signal(false);
  protected readonly versionsBusy = signal(false);
  private versionsLoadedFor: string | null = null;

  ngOnInit(): void {
    this.service.refresh();
    this.service.loadUnderlyings();
  }

  protected onRefresh(): void {
    this.service.refresh();
  }

  protected onOpen(name: string): void {
    this.service.select(name);
    this.versions.set([]);
    this.versionsLoadedFor = null;
  }

  protected onBackToList(): void {
    this.service.select(null);
  }

  protected onSaveDefinition(definition: StrategyDefinition): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.saving.set(true);
    this.service.saveDefinition(name, definition).subscribe({
      next: () => this.saving.set(false),
      error: () => this.saving.set(false),
    });
  }

  protected onTabActivated(tab: EditorTab): void {
    if (tab === 'deploy') this.ensureVersionsLoaded();
  }

  private ensureVersionsLoaded(): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name || this.versionsLoadedFor === name) return;
    this.versionsLoadedFor = name;
    this.versionsLoading.set(true);
    this.versionService.listVersions(name).subscribe({
      next: (versions) => {
        this.versions.set(versions);
        this.versionsLoading.set(false);
      },
      error: () => this.versionsLoading.set(false),
    });
  }

  private refreshVersions(): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.versionService.listVersions(name).subscribe((versions) => this.versions.set(versions));
  }

  protected onValidateClicked(): void {
    const name = this.service.selectedStrategy()?.name;
    if (name) this.service.validate(name).subscribe();
  }

  protected onMarkReadyClicked(): void {
    const name = this.service.selectedStrategy()?.name;
    if (name) this.service.markReady(name).subscribe();
  }

  protected onPublishClicked(changeNote: string | undefined): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.deploymentBusy.set(true);
    this.service.publish(name, changeNote).subscribe({
      next: () => {
        this.deploymentBusy.set(false);
        this.refreshVersions();
      },
      error: () => this.deploymentBusy.set(false),
    });
  }

  protected onDeployClicked(): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.deploymentBusy.set(true);
    this.service.deploy(name).subscribe({
      next: () => this.deploymentBusy.set(false),
      error: () => this.deploymentBusy.set(false),
    });
  }

  protected onPauseClicked(): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.deploymentBusy.set(true);
    this.service.pause(name).subscribe({
      next: () => this.deploymentBusy.set(false),
      error: () => this.deploymentBusy.set(false),
    });
  }

  protected onResumeClicked(): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.deploymentBusy.set(true);
    this.service.resume(name).subscribe({
      next: () => this.deploymentBusy.set(false),
      error: () => this.deploymentBusy.set(false),
    });
  }

  protected onArchiveClicked(): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.deploymentBusy.set(true);
    this.service.archive(name).subscribe({
      next: () => this.deploymentBusy.set(false),
      error: () => this.deploymentBusy.set(false),
    });
  }

  protected onCreateVersionClicked(): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.versionsBusy.set(true);
    this.versionService.createVersion(name).subscribe({
      next: () => {
        this.versionsBusy.set(false);
        this.refreshVersions();
      },
      error: () => this.versionsBusy.set(false),
    });
  }

  protected onRestoreClicked(version: string): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.versionsBusy.set(true);
    this.versionService.restoreVersion(name, version).subscribe({
      next: (strategy) => {
        this.versionsBusy.set(false);
        this.service.upsertLocal(strategy); // applies the restored row directly — see upsertLocal's own docstring
        this.service.invalidateValidation();
        this.service.refresh();
      },
      error: () => this.versionsBusy.set(false),
    });
  }

  protected onRollbackClicked(version: string): void {
    const name = this.service.selectedStrategy()?.name;
    if (!name) return;
    this.versionsBusy.set(true);
    this.versionService.rollbackVersion(name, version).subscribe({
      next: (strategy) => {
        this.versionsBusy.set(false);
        this.service.upsertLocal(strategy); // applies the rolled-back row directly — see upsertLocal's own docstring
        this.service.invalidateValidation();
        this.service.refresh();
      },
      error: () => this.versionsBusy.set(false),
    });
  }

  protected onCreateClicked(): void {
    this.createDialogVisible.set(true);
  }

  protected onCreateCancelled(): void {
    this.createDialogVisible.set(false);
  }

  protected onCreateSubmitted(value: CreateStrategyFormValue): void {
    this.creating.set(true);
    const definition: StrategyDefinition = { ...emptyStrategyDefinition(), metadata: { ...emptyStrategyDefinition().metadata } };
    this.service.createStrategy(value.name, value.description || null, value.category, definition).subscribe({
      next: () => {
        this.creating.set(false);
        this.createDialogVisible.set(false);
      },
      error: () => this.creating.set(false),
    });
  }

  protected onCloneClicked(name: string): void {
    this.cloneDialogSource.set(name);
  }

  protected onCloneCancelled(): void {
    this.cloneDialogSource.set(null);
  }

  protected onCloneSubmitted(newName: string): void {
    const source = this.cloneDialogSource();
    if (!source) return;
    this.cloning.set(true);
    this.service.clone(source, newName).subscribe({
      next: () => {
        this.cloning.set(false);
        this.cloneDialogSource.set(null);
      },
      error: () => this.cloning.set(false),
    });
  }

  protected onDeleteClicked(name: string): void {
    this.deleteTarget.set(name);
  }

  protected onDeleteCancelled(): void {
    this.deleteTarget.set(null);
  }

  protected onDeleteConfirmed(): void {
    const name = this.deleteTarget();
    if (!name) return;
    this.deleting.set(true);
    this.service.deleteStrategy(name).subscribe({
      next: () => {
        this.deleting.set(false);
        this.deleteTarget.set(null);
      },
      error: () => this.deleting.set(false),
    });
  }
}
