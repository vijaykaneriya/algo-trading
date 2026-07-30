import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { StrategyBuilderComponent } from '@features/strategy-builder/strategy-builder.component';
import { StrategyListComponent } from '@features/strategy-builder/components/strategy-list/strategy-list.component';
import { StrategyEditorComponent } from '@features/strategy-builder/components/strategy-editor/strategy-editor.component';
import { buildRawStrategy, buildRawStrategyDefinition } from '@features/strategy-builder/testing/strategy-builder.testing';
import type { RawStrategyListResponse } from '@features/strategy/models/strategy.model';

function setup() {
  TestBed.configureTestingModule({
    imports: [StrategyBuilderComponent],
    providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const fixture = TestBed.createComponent(StrategyBuilderComponent);
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.detectChanges(); // ngOnInit -> refresh()
  httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy()] } satisfies RawStrategyListResponse);
  fixture.detectChanges();

  return { fixture, httpMock };
}

describe('StrategyBuilderComponent', () => {
  it('loads and renders the strategy list', () => {
    const { fixture } = setup();
    expect(fixture.debugElement.query(By.directive(StrategyListComponent))).toBeTruthy();
    expect(fixture.debugElement.query(By.directive(StrategyEditorComponent))).toBeFalsy();
  });

  it('opening a strategy swaps the list for the editor', () => {
    const { fixture } = setup();
    const list = fixture.debugElement.query(By.directive(StrategyListComponent)).componentInstance as StrategyListComponent;

    list.opened.emit('MyStrategy');
    fixture.detectChanges();

    expect(fixture.debugElement.query(By.directive(StrategyEditorComponent))).toBeTruthy();
    expect(fixture.debugElement.query(By.directive(StrategyListComponent))).toBeFalsy();
  });

  it('Back to List returns to the list view', () => {
    const { fixture } = setup();
    const list = fixture.debugElement.query(By.directive(StrategyListComponent)).componentInstance as StrategyListComponent;
    list.opened.emit('MyStrategy');
    fixture.detectChanges();

    const editor = fixture.debugElement.query(By.directive(StrategyEditorComponent)).componentInstance as StrategyEditorComponent;
    editor.backClicked.emit();
    fixture.detectChanges();

    expect(fixture.debugElement.query(By.directive(StrategyListComponent))).toBeTruthy();
  });

  it('creating a strategy posts to the strategies endpoint and refreshes on success', () => {
    const { fixture, httpMock } = setup();

    fixture.componentInstance['onCreateSubmitted']({ name: 'New', description: '', category: 'general' });

    const createReq = httpMock.expectOne((r) => r.method === 'POST' && r.url === API_PATHS.strategies);
    createReq.flush(buildRawStrategy({ name: 'New' }));
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy({ name: 'New' })] } satisfies RawStrategyListResponse);

    expect(fixture.componentInstance['createDialogVisible']()).toBe(false);
  });

  it('deleting a strategy calls DELETE and clears the confirm dialog', () => {
    const { fixture, httpMock } = setup();

    fixture.componentInstance['onDeleteClicked']('MyStrategy');
    fixture.detectChanges();
    expect(fixture.componentInstance['deleteTarget']()).toBe('MyStrategy');

    fixture.componentInstance['onDeleteConfirmed']();
    httpMock.expectOne((r) => r.method === 'DELETE' && r.url === `${API_PATHS.strategies}/MyStrategy`).flush({ deleted: true, name: 'MyStrategy' });
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 0, strategies: [] } satisfies RawStrategyListResponse);

    expect(fixture.componentInstance['deleteTarget']()).toBeNull();
  });

  it('opening a strategy then activating the Deploy tab lazily loads versions exactly once', () => {
    const { fixture, httpMock } = setup();
    const list = fixture.debugElement.query(By.directive(StrategyListComponent)).componentInstance as StrategyListComponent;
    list.opened.emit('MyStrategy');
    fixture.detectChanges();

    fixture.componentInstance['onTabActivated']('deploy');
    httpMock.expectOne((r) => r.method === 'GET' && r.url === `${API_PATHS.strategies}/MyStrategy/versions`).flush([]);
    expect(fixture.componentInstance['versions']()).toEqual([]);

    // Activating the same tab again for the same strategy must not refetch.
    fixture.componentInstance['onTabActivated']('deploy');
    httpMock.expectNone((r) => r.method === 'GET' && r.url === `${API_PATHS.strategies}/MyStrategy/versions`);
  });

  it('Validate posts to the validate endpoint for the selected strategy', () => {
    const { fixture, httpMock } = setup();
    const list = fixture.debugElement.query(By.directive(StrategyListComponent)).componentInstance as StrategyListComponent;
    list.opened.emit('MyStrategy');
    fixture.detectChanges();

    fixture.componentInstance['onValidateClicked']();
    const req = httpMock.expectOne((r) => r.method === 'POST' && r.url === `${API_PATHS.strategies}/MyStrategy/validate`);
    req.flush({ valid: true, errors: [], warnings: [] });
    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy()] } satisfies RawStrategyListResponse);

    expect(fixture.componentInstance['service'].validation()).toEqual({ valid: true, errors: [], warnings: [] });
  });

  it('Deploy sets deploymentBusy while in flight and clears it on completion', () => {
    const { fixture, httpMock } = setup();
    const list = fixture.debugElement.query(By.directive(StrategyListComponent)).componentInstance as StrategyListComponent;
    list.opened.emit('MyStrategy');
    fixture.detectChanges();

    fixture.componentInstance['onDeployClicked']();
    expect(fixture.componentInstance['deploymentBusy']()).toBe(true);

    const req = httpMock.expectOne((r) => r.method === 'POST' && r.url === `${API_PATHS.strategies}/MyStrategy/deploy`);
    req.flush(buildRawStrategy({ builder_status: 'PAPER_TRADING' }));

    expect(fixture.componentInstance['deploymentBusy']()).toBe(false);
  });

  it('Restore applies the restored definition immediately, without waiting for the list refresh to resolve', () => {
    // Regression test: onRestoreClicked used to call service.select(name), which reads the
    // not-yet-refreshed local strategies array — so the editor kept showing the pre-restore
    // rules until some later, unrelated action happened to re-run select(). Fixed by applying
    // the restore response's own definition directly via service.upsertLocal().
    const { fixture, httpMock } = setup();
    const list = fixture.debugElement.query(By.directive(StrategyListComponent)).componentInstance as StrategyListComponent;
    list.opened.emit('MyStrategy');
    fixture.detectChanges();

    const restoredDefinition = buildRawStrategyDefinition({
      entry_rules: { operator: 'AND', blocks: [{ id: 'r1', type: 'RSI', enabled: true, order: 0, params: { period: 14, threshold: 30 } }] },
    });

    fixture.componentInstance['onRestoreClicked']('1.0.0');
    const restoreReq = httpMock.expectOne((r) => r.method === 'POST' && r.url === `${API_PATHS.strategies}/MyStrategy/versions/1.0.0/restore`);
    restoreReq.flush(buildRawStrategy({ builder_status: 'DRAFT', builder_definition: restoredDefinition as unknown as Record<string, unknown> }));

    // Assert BEFORE the list-refresh GET below resolves — this is exactly the window where the old code was stale.
    expect(fixture.componentInstance['service'].selectedDefinition()?.entryRules.blocks[0].type).toBe('RSI');
    expect(fixture.componentInstance['service'].validation()).toBeNull();

    httpMock.expectOne((r) => r.url === API_PATHS.strategies).flush({ count: 1, strategies: [buildRawStrategy({ builder_status: 'DRAFT' })] } satisfies RawStrategyListResponse);

    expect(fixture.componentInstance['versionsBusy']()).toBe(false);
    expect(fixture.componentInstance['service'].selectedName()).toBe('MyStrategy');
  });
});
