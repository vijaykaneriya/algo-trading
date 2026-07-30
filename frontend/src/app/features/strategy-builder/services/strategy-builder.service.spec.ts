import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { StrategyBuilderService } from '@features/strategy-builder/services/strategy-builder.service';
import { buildRawStrategy } from '@features/strategy-builder/testing/strategy-builder.testing';
import { emptyStrategyDefinition } from '@features/strategy-builder/utils/strategy-definition.util';
import type { RawStrategyListResponse } from '@features/strategy/models/strategy.model';

function setup() {
  TestBed.configureTestingModule({
    providers: [StrategyBuilderService, provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting()],
  });
  const service = TestBed.inject(StrategyBuilderService);
  const httpMock = TestBed.inject(HttpTestingController);
  return { service, httpMock };
}

describe('StrategyBuilderService', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('refresh() loads and maps the strategy list', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy()] } satisfies RawStrategyListResponse);

    expect(service.strategies().length).toBe(1);
    expect(service.strategies()[0].name).toBe('MyStrategy');
    expect(service.loading()).toBe(false);
  });

  it('refresh() isolates a failure into error() without throwing', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush('boom', { status: 500, statusText: 'Server Error' });

    expect(service.error()).toContain('Failed to load');
    expect(service.strategies()).toEqual([]);
  });

  it('builderStrategies() filters to rows with a non-null builder_definition', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({
      count: 2,
      strategies: [buildRawStrategy({ name: 'Authored' }), buildRawStrategy({ name: 'Demo', builder_definition: null })],
    } satisfies RawStrategyListResponse);

    expect(service.builderStrategies().map((s) => s.name)).toEqual(['Authored']);
  });

  it('select() populates selectedStrategy and selectedDefinition', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy()] } satisfies RawStrategyListResponse);

    service.select('MyStrategy');

    expect(service.selectedStrategy()?.name).toBe('MyStrategy');
    expect(service.selectedDefinition()?.entryRules.blocks[0].type).toBe('EMA_CROSS');
  });

  it('select(null) clears the selection and validation state', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy()] } satisfies RawStrategyListResponse);
    service.select('MyStrategy');

    service.select(null);

    expect(service.selectedStrategy()).toBeNull();
    expect(service.selectedDefinition()).toBeNull();
  });

  it('createStrategy() posts the raw (snake_case) definition and refreshes on success', () => {
    const { service, httpMock } = setup();
    service.createStrategy('New', 'desc', 'trend', emptyStrategyDefinition()).subscribe();

    const createReq = httpMock.expectOne((r) => r.method === 'POST' && r.url === API_PATHS.strategies);
    expect(createReq.request.body.definition.entry_rules).toBeDefined();
    createReq.flush(buildRawStrategy({ name: 'New' }));

    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy({ name: 'New' })] } satisfies RawStrategyListResponse);
  });

  it('validate() updates validation() from the response and refreshes the strategy list', () => {
    const { service, httpMock } = setup();
    service.validate('MyStrategy').subscribe();
    httpMock.expectOne(`${API_PATHS.strategies}/MyStrategy/validate`).flush({ valid: false, errors: ['At least one Exit Rule is required.'], warnings: [] });
    // validate() sets builder_status server-side (see the service's own docstring) — refresh() is what picks that up locally.
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy()] } satisfies RawStrategyListResponse);

    expect(service.validation()?.valid).toBe(false);
    expect(service.validating()).toBe(false);
  });

  it('validate() has no result before it is ever called', () => {
    const { service } = setup();
    expect(service.validation()).toBeNull();
  });

  it('deploy() success updates the local row without a full refresh', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy({ builder_status: 'PUBLISHED' })] } satisfies RawStrategyListResponse);

    service.deploy('MyStrategy').subscribe();
    httpMock.expectOne(`${API_PATHS.strategies}/MyStrategy/deploy`).flush(buildRawStrategy({ builder_status: 'PAPER_TRADING', is_registered: false }));

    expect(service.strategies()[0].builderStatus).toBe('PAPER_TRADING');
  });

  it('deleteStrategy() clears selection and refreshes', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy()] } satisfies RawStrategyListResponse);
    service.select('MyStrategy');

    service.deleteStrategy('MyStrategy').subscribe();
    httpMock.expectOne((r) => r.method === 'DELETE' && r.url === `${API_PATHS.strategies}/MyStrategy`).flush({ deleted: true, name: 'MyStrategy' });
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 0, strategies: [] } satisfies RawStrategyListResponse);

    expect(service.selectedStrategy()).toBeNull();
  });
});
