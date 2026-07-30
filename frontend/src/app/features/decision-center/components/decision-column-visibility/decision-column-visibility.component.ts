import { ChangeDetectionStrategy, Component, input, output, signal } from '@angular/core';

import { DECISION_COLUMNS, type DecisionColumnKey } from '@features/decision-center/components/decision-table/decision-table.component';

/** Signal-backed show/hide dropdown for the decision table's columns — no equivalent exists elsewhere in the frontend to reuse (see this feature's README). */
@Component({
  selector: 'app-decision-column-visibility',
  standalone: true,
  templateUrl: './decision-column-visibility.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionColumnVisibilityComponent {
  readonly visibleColumns = input.required<ReadonlySet<DecisionColumnKey>>();
  readonly visibilityChanged = output<ReadonlySet<DecisionColumnKey>>();

  protected readonly open = signal(false);
  protected readonly columns = DECISION_COLUMNS;

  protected toggleOpen(): void {
    this.open.update((v) => !v);
  }

  protected isVisible(key: DecisionColumnKey): boolean {
    return this.visibleColumns().has(key);
  }

  protected toggleColumn(key: DecisionColumnKey): void {
    const next = new Set(this.visibleColumns());
    if (next.has(key)) {
      next.delete(key);
    } else {
      next.add(key);
    }
    this.visibilityChanged.emit(next);
  }
}
