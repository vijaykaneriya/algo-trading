/** Matches `backend/src/api/v1/schemas/strategy_builder.py::StrategyValidationResponse` exactly — no snake_case fields, so no Raw/domain split is needed. `null` (not this shape) is what every consumer uses to mean "not yet validated" — see `StrategyBuilderService.validation`/`ValidationPanelComponent`. */
export interface StrategyValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
}
