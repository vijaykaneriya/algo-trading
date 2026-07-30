import type { RawStrategyDefinition, StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import { toStrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import type { BuilderStatus } from '@features/strategy-builder/models/builder-status.model';

/** Verified against `backend/src/api/v1/schemas/strategy_builder.py::StrategyVersionResponse`. */
export interface RawStrategyVersion {
  id: string;
  strategy_id: string;
  version: string;
  definition_snapshot: RawStrategyDefinition;
  builder_status_at_snapshot: BuilderStatus;
  change_note: string | null;
  created_by: string | null;
  created_at: string;
}

export interface StrategyVersion {
  id: string;
  strategyId: string;
  version: string;
  definitionSnapshot: StrategyDefinition;
  builderStatusAtSnapshot: BuilderStatus;
  changeNote: string | null;
  createdBy: string | null;
  createdAt: Date;
}

export function toStrategyVersion(raw: RawStrategyVersion): StrategyVersion {
  return {
    id: raw.id,
    strategyId: raw.strategy_id,
    version: raw.version,
    definitionSnapshot: toStrategyDefinition(raw.definition_snapshot),
    builderStatusAtSnapshot: raw.builder_status_at_snapshot,
    changeNote: raw.change_note,
    createdBy: raw.created_by,
    createdAt: new Date(raw.created_at),
  };
}
