import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import type { StrategyValidationResult } from '@features/strategy-builder/models/strategy-validation.model';

/**
 * Triggers the real backend validation (`POST /strategies/{name}/validate`)
 * and shows its result — never computes validity itself. The client-side
 * `StrategyValidationService` exists purely for instant feedback while
 * editing (see its own docstring); this panel only ever reflects what the
 * backend actually returned, since only that call sets `builder_status`.
 */
@Component({
  selector: 'app-validation-panel',
  standalone: true,
  imports: [ButtonComponent],
  templateUrl: './validation-panel.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ValidationPanelComponent {
  readonly result = input<StrategyValidationResult | null>(null);
  readonly validating = input(false, { transform: booleanAttribute });
  readonly dirty = input(false, { transform: booleanAttribute });

  readonly validateClicked = output<void>();
}
