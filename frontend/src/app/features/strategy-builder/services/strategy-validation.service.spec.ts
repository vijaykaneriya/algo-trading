import { StrategyValidationService } from '@features/strategy-builder/services/strategy-validation.service';
import { emptyStrategyDefinition } from '@features/strategy-builder/utils/strategy-definition.util';

describe('StrategyValidationService', () => {
  it('delegates to validateStrategyDefinitionLocally', () => {
    const service = new StrategyValidationService();
    const result = service.validateLocally(emptyStrategyDefinition());
    expect(result.valid).toBe(false);
    expect(result.errors.length).toBe(2); // no entry rule, no exit rule
  });
});
