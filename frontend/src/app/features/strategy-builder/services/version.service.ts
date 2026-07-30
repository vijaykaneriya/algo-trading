import { Injectable, inject } from '@angular/core';
import { map } from 'rxjs';
import type { Observable } from 'rxjs';

import { ApiService } from '@core/api/api.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import type { RawStrategy, Strategy } from '@features/strategy/models/strategy.model';
import { toStrategy } from '@features/strategy/models/strategy.model';

import type { RawStrategyVersion, StrategyVersion } from '@features/strategy-builder/models/strategy-version.model';
import { toStrategyVersion } from '@features/strategy-builder/models/strategy-version.model';
import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';
import type { StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';

export interface VersionDiffEntry {
  section: string;
  description: string;
}

function diffBlocks(section: string, before: RuleBlock[], after: RuleBlock[]): VersionDiffEntry[] {
  const entries: VersionDiffEntry[] = [];
  const beforeById = new Map(before.map((b) => [b.id, b]));
  const afterById = new Map(after.map((b) => [b.id, b]));

  for (const block of after) {
    if (!beforeById.has(block.id)) entries.push({ section, description: `Added ${block.type}` });
  }
  for (const block of before) {
    if (!afterById.has(block.id)) entries.push({ section, description: `Removed ${block.type}` });
  }
  for (const block of after) {
    const prior = beforeById.get(block.id);
    if (prior && (JSON.stringify(prior.params) !== JSON.stringify(block.params) || prior.enabled !== block.enabled)) {
      entries.push({ section, description: `Changed ${block.type}` });
    }
  }
  return entries;
}

/**
 * Owns everything version-related — HTTP calls (a small, dedicated seam
 * distinct from `StrategyBuilderService`'s CRUD/workflow calls) plus the
 * Compare Versions diff, which is pure presentation logic (block-level
 * added/removed/changed by id) and never touched by the backend.
 */
@Injectable()
export class VersionService {
  private readonly api = inject(ApiService);

  listVersions(name: string): Observable<StrategyVersion[]> {
    return this.api.get<RawStrategyVersion[]>(`${API_PATHS.strategies}/${name}/versions`).pipe(map((rows) => rows.map(toStrategyVersion)));
  }

  getVersion(name: string, version: string): Observable<StrategyVersion> {
    return this.api.get<RawStrategyVersion>(`${API_PATHS.strategies}/${name}/versions/${version}`).pipe(map(toStrategyVersion));
  }

  createVersion(name: string, changeNote?: string): Observable<StrategyVersion> {
    return this.api.post<RawStrategyVersion>(`${API_PATHS.strategies}/${name}/versions`, { change_note: changeNote ?? null }).pipe(map(toStrategyVersion));
  }

  restoreVersion(name: string, version: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/versions/${version}/restore`, {}).pipe(map(toStrategy));
  }

  rollbackVersion(name: string, version: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/versions/${version}/rollback`, {}).pipe(map(toStrategy));
  }

  /** Compares two definitions block-by-block (matched by `id`) across all three rule sections — added/removed/changed, nothing more granular than that. */
  diff(before: StrategyDefinition, after: StrategyDefinition): VersionDiffEntry[] {
    return [
      ...diffBlocks('Entry Rules', before.entryRules.blocks, after.entryRules.blocks),
      ...diffBlocks('Confirmation Rules', before.confirmationRules.blocks, after.confirmationRules.blocks),
      ...diffBlocks('Exit Rules', before.exitRules.blocks, after.exitRules.blocks),
    ];
  }
}
