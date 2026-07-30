import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { RiskCenterToolbarComponent } from '@features/risk-center/components/risk-center-toolbar/risk-center-toolbar.component';
import { RiskViolationsTableComponent } from '@features/risk-center/components/risk-violations-table/risk-violations-table.component';
import type { RiskViolationFilters } from '@features/risk-center/models/risk-violation-filters.model';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

/** Composes the toolbar (search/rule filter/export) + violations table — the toolbar is scoped to this tab only, since it's the only tab with filterable list data. */
@Component({
  selector: 'app-violations-tab',
  standalone: true,
  imports: [RiskCenterToolbarComponent, RiskViolationsTableComponent],
  templateUrl: './violations-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ViolationsTabComponent {
  readonly violations = input<RiskEvaluation[]>([]);
  readonly filters = input<RiskViolationFilters>({ search: '', rule: null });
  readonly rules = input<string[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });

  readonly filtersChanged = output<RiskViolationFilters>();
  readonly exportClicked = output<void>();
  readonly violationSelected = output<RiskEvaluation>();
  readonly retry = output<void>();
}
