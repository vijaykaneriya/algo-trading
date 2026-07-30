import { Injectable } from '@angular/core';

import type { StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import type { StrategyValidationResult } from '@features/strategy-builder/models/strategy-validation.model';
import { validateStrategyDefinitionLocally } from '@features/strategy-builder/utils/strategy-validation.util';

/**
 * Thin, stateless wrapper around `validateStrategyDefinitionLocally()` —
 * kept as an injectable service (rather than calling the util directly
 * from components) so components depend on an interface, not a concrete
 * pure function, matching this codebase's `StrategyBuilderService`-style
 * seam. Non-authoritative: `StrategyBuilderService.validate()` is the
 * only call that actually sets `builder_status`.
 */
@Injectable({ providedIn: 'root' })
export class StrategyValidationService {
  validateLocally(definition: StrategyDefinition): StrategyValidationResult {
    return validateStrategyDefinitionLocally(definition);
  }
}
