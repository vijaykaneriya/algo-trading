import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { BuilderStatus } from '@features/strategy-builder/models/builder-status.model';

const TONE_BY_BUILDER_STATUS: Record<BuilderStatus, StatusTone> = {
  DRAFT: 'neutral',
  VALIDATED: 'info',
  READY: 'info',
  PUBLISHED: 'success',
  PAPER_TRADING: 'success',
  PAUSED: 'warning',
  ARCHIVED: 'neutral',
  DEPRECATED: 'danger',
};

/**
 * Takes `string`, not `BuilderStatus` — `Strategy.builderStatus` (the
 * shared `features/strategy` model) is deliberately loosely typed to
 * avoid that model depending on this feature (see its own docstring),
 * so callers passing it through can't statically guarantee one of the 8
 * known values. Falls back to `'neutral'` for anything unrecognized
 * rather than throwing, consistent with never trusting wire data blindly.
 */
export function toneForBuilderStatus(status: string): StatusTone {
  return (TONE_BY_BUILDER_STATUS as Record<string, StatusTone>)[status] ?? 'neutral';
}

/** Statuses from which the editor's Save Draft path resets to DRAFT — mirrors `StrategyRegistryService.update_definition()`'s server-side rule, kept here purely for a UI hint (e.g. "editing will reset validation"), never as an authority. `string`-typed for the same reason as `toneForBuilderStatus()` above. */
export const INVALIDATED_ON_EDIT: ReadonlySet<string> = new Set<BuilderStatus>(['VALIDATED', 'READY', 'PUBLISHED']);
