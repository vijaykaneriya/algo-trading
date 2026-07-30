import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { VersionService } from '@features/strategy-builder/services/version.service';
import { buildRawStrategy, buildRawStrategyVersion } from '@features/strategy-builder/testing/strategy-builder.testing';
import { emptyStrategyDefinition } from '@features/strategy-builder/utils/strategy-definition.util';
import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';

function setup() {
  TestBed.configureTestingModule({
    providers: [VersionService, provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting()],
  });
  return { service: TestBed.inject(VersionService), httpMock: TestBed.inject(HttpTestingController) };
}

function block(overrides: Partial<RuleBlock> = {}): RuleBlock {
  return { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: {}, ...overrides };
}

describe('VersionService', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('listVersions() maps every row', () => {
    const { service, httpMock } = setup();
    service.listVersions('MyStrategy').subscribe((versions) => expect(versions.length).toBe(1));
    httpMock.expectOne(`${API_PATHS.strategies}/MyStrategy/versions`).flush([buildRawStrategyVersion()]);
  });

  it('createVersion() posts an optional change_note', () => {
    const { service, httpMock } = setup();
    service.createVersion('MyStrategy', 'checkpoint').subscribe();
    const req = httpMock.expectOne(`${API_PATHS.strategies}/MyStrategy/versions`);
    expect(req.request.body).toEqual({ change_note: 'checkpoint' });
    req.flush(buildRawStrategyVersion());
  });

  it('restoreVersion() and rollbackVersion() hit distinct endpoints', () => {
    const { service, httpMock } = setup();
    let restored: string | undefined;
    let rolledBack: string | undefined;

    service.restoreVersion('MyStrategy', '1.1.0').subscribe((s) => (restored = s.builderStatus));
    httpMock.expectOne(`${API_PATHS.strategies}/MyStrategy/versions/1.1.0/restore`).flush(buildRawStrategy({ builder_status: 'DRAFT' }));

    service.rollbackVersion('MyStrategy', '1.1.0').subscribe((s) => (rolledBack = s.builderStatus));
    httpMock.expectOne(`${API_PATHS.strategies}/MyStrategy/versions/1.1.0/rollback`).flush(buildRawStrategy({ builder_status: 'PUBLISHED' }));

    expect(restored).toBe('DRAFT');
    expect(rolledBack).toBe('PUBLISHED');
  });

  describe('diff()', () => {
    it('reports added, removed, and changed blocks by id', () => {
      const { service } = setup();
      const before = emptyStrategyDefinition();
      before.entryRules.blocks = [block({ id: 'stays' }), block({ id: 'removed', type: 'RSI' })];

      const after = emptyStrategyDefinition();
      after.entryRules.blocks = [block({ id: 'stays', params: { fast: 12 } }), block({ id: 'added', type: 'MACD' })];

      const entries = service.diff(before, after);
      const descriptions = entries.map((e) => e.description);

      expect(descriptions).toContain('Added MACD');
      expect(descriptions).toContain('Removed RSI');
      expect(descriptions).toContain('Changed EMA_CROSS');
    });

    it('reports nothing for identical definitions', () => {
      const { service } = setup();
      const definition = emptyStrategyDefinition();
      definition.entryRules.blocks = [block()];
      expect(service.diff(definition, definition)).toEqual([]);
    });
  });
});
