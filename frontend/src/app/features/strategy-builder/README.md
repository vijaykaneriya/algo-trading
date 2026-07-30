# features/strategy-builder

Step S1's Enterprise Strategy Builder — a visual, drag-and-drop **authoring/deployment console** over the existing Strategy Engine, never a trading engine itself. Every rule a user composes here is persisted and versioned; **nothing in this feature interprets or executes a rule** — that remains exclusively the job of a strategy's own hardcoded Python class (`domain/interfaces/strategy.py`'s 4-method ABC), if one happens to be registered for the strategy's name. Reuses `ApiService`/`API_PATHS`, `@features/strategy`'s `Strategy`/`toStrategy()` model (extended, not duplicated), `DecisionPaginationComponent` (a 4th reuse), the `ConfirmDialogComponent` raw-modal pattern, and adds `@angular/cdk/drag-drop` as this session's first new frontend dependency.

## Gap Analysis (as of this step)

| # | Question | Answer |
|---|---|---|
| 1 | Existing Strategy Builder functionality | None. `features/strategy` (Strategy Management) only lists/enables/disables/pauses/resumes/configures strategies that are already-registered Python classes — no create/edit/version/validate/publish concept exists anywhere, frontend or backend. No disabled nav placeholder existed either (unlike `orders`/`risk` before their own features shipped) — `strategy-builder` is a genuinely new `NavItem`. |
| 2 | Backend APIs | None existed for authoring. This step adds 15 new routes under the existing `/strategies` prefix (`api/v1/routes/strategy_builder.py`, a separate `APIRouter` merged alongside the existing one): `POST /strategies` (create), `GET`/`PUT /strategies/{name}/definition`, `POST .../validate`, `.../mark-ready`, `.../publish`, `.../deploy`, `.../archive`, `.../clone`, `DELETE /strategies/{name}`, and 5 version routes (`GET`/`POST .../versions`, `GET .../versions/{v}`, `POST .../versions/{v}/restore`, `.../rollback`). `.../deploy` internally reuses the *existing* `enable()` transition — see Known gaps below on what Deploy actually does. |
| 3 | WebSocket topics | None. `'strategy'` events already flow to `@features/strategy`'s own `StrategyService` — this feature deliberately does not inject `RealtimeService` a second time (same reasoning as Decision/Risk/Order Center: single-operator editing session, not a live monitoring console). A definition edit or workflow transition here is only reflected in this feature's own signals after its own HTTP call resolves; if another session pushes a `'strategy'` WS event for the same row, this feature's local state will not pick it up until the next manual `refresh()`. |
| 4 | Strategy data model | `StrategyModel.config` (the existing 7-field operational config) is **not safe to reuse** for rule definitions — `StrategyRegistryService.update_config()` does a full-column overwrite using only `StrategyConfig`'s known fields, which would silently destroy any builder JSON stored there. This is the single finding that shaped the whole schema: `builder_definition` (nullable JSONB) and `builder_status` (a brand-new, completely separate lifecycle string) are new columns, never touching `config`. `builder_definition IS NOT NULL` is also the authoritative signal for "this is a builder-authored row" — no separate boolean flag. |
| 5 | Reusable components | `Badge`, `Button`, `EmptyState`, `PageContainer`, `ConfirmDialog` (raw-modal pattern, cloned, not a real Bootstrap JS instance — this app never loads the Bootstrap JS bundle, confirmed by grep). `DecisionPaginationComponent` reused a 4th time for the strategy list table. |
| 6 | Reusable DTOs | `Strategy`/`RawStrategy`/`toStrategy()` from `@features/strategy/models/strategy.model.ts` — extended with `builder_status`/`builder_definition` (raw) and `builderStatus`/`builderDefinition` (domain) fields rather than forking a parallel model. `StrategyResponse` (backend Pydantic schema) was likewise extended in place instead of a duplicate `StrategyBuilderResponse` (deleted after discovering Starlette would silently shadow a second `GET /strategies` list route). |
| 7 | What was missing | Everything rule-composition-specific: the entire `builder_definition` JSON shape and its versioning, the rule-type catalog (24 static types across Entry/Confirmation/Exit — presentational only, drives the Property Panel's form, calls no backend indicator), the CDK-based canvas, and the 8-state authoring lifecycle (`DRAFT → VALIDATED → READY → PUBLISHED → PAPER_TRADING ⇄ PAUSED → ARCHIVED`, with `DEPRECATED` reserved but unreachable from this UI). No backend rule-interpreter exists or was built — see Known gaps. |

## Known gaps — read before trusting what a button in this feature actually does

**The most important one — "Deploy to Paper" does not make a strategy trade:**
`DeploymentPanelComponent`'s Deploy button calls the backend's `deploy()`, which sets `builder_status=PAPER_TRADING` and internally calls the *existing* `enable()` (the same one `@features/strategy`'s Strategy Management page has always used) — a real, durable status change. But **only a strategy that is also a registered Python class** (today, only `DemoStrategy`, which is always-HOLD) is ever actually evaluated by the runtime. The confirm dialog dynamically reads `strategy.isRegistered` and shows an honest disclosure — *"will NOT generate real signals yet"* — whenever it's false, which today is every builder-authored strategy. This is a deliberate design decision (see the plan's scoping), not an oversight: building a rule-interpreter bridge is a backend-engine-level project out of scope for this authoring step.

**Two status dimensions, never conflated:**
`status` (`StrategyStatus`: INITIALIZING/RUNNING/PAUSED/DISABLED/WAITING) is owned entirely by the pre-existing enable/disable/pause/resume routes and `StrategyRegistryService`'s original transition table. `builder_status` (`BuilderStatus`, this step's addition) is a separate authoring lifecycle. `Deploy`/`Pause` in this feature move `builder_status` and, as a side effect, also drive the old `status` via the same `enable()`/`disable()`/`pause_deployment()`/`resume_deployment()` calls Strategy Management always had — so the two stay consistent, but they answer different questions ("is this authored strategy through its authoring workflow?" vs. "is the runtime currently allowed to evaluate it?").

**No cross-block validation exists, by design:** the definition schema is a flat list of rule blocks per section with no references between blocks — there is no graph structure for a cycle to exist in, so "Circular Dependencies" is not a validation check here. If a future step adds cross-block references, this is where that check would be added.

**Deferred to a follow-up step, not built at all in this slice:** Risk Rule attachment UI, Position Sizing panel, Trade Management panel, the Template gallery (a static catalog stub exists in `services/template.service.ts` but no UI consumes it yet), Import/Export, Deploy-to-**Live** (only Paper), Schedule Deployment, and canvas polish (minimap/zoom). The canvas itself is real — genuine `@angular/cdk/drag-drop` reordering, not a placeholder — the reduction is in which sections/actions exist, not in faking the ones that do.

**Client-side validation is a UX convenience only, never authoritative:** `utils/strategy-validation.util.ts::validateStrategyDefinitionLocally()` mirrors the backend's own checks for instant in-canvas feedback, but only the backend's `POST /validate` response ever sets `builder_status=VALIDATED` — the one call that actually unlocks Mark Ready/Publish.

## Architecture

```
StrategyBuilderComponent (page)
        │  reads StrategyBuilderService + VersionService only
        ▼
StrategyBuilderService (route-scoped, like OrderCenterService/RiskCenterService)
  strategies, selectedStrategy, selectedDefinition, validation, validating
        │
        ├──▶ ApiService ──▶ GET/POST/PUT/DELETE /strategies...       ─── CRUD + workflow transitions
        │
        ✕  no RealtimeService.on('strategy') subscription — @features/strategy's
           StrategyService remains the one place that event is consumed

VersionService (route-scoped, separate from the CRUD/workflow service)
  listVersions / getVersion / createVersion / restoreVersion / rollbackVersion
  diff() — pure, client-side, block-by-block compare, never touches the backend
```

`StrategyBuilderComponent` swaps between `StrategyListComponent` and `StrategyEditorComponent` (never both mounted); `StrategyEditorComponent` hosts three tabs — Overview (metadata + market selection), Rules (`StrategyCanvasComponent`, the CDK drag-drop pipeline for Entry/Confirmation/Exit), and Deploy & Versions (`ValidationPanelComponent` + `DeploymentPanelComponent` + `VersionHistoryPanelComponent`, lazily populated with version data on first activation of that tab).

## Data flow

1. `StrategyBuilderComponent.ngOnInit()` calls `StrategyBuilderService.refresh()` — `GET /strategies` (the same endpoint Strategy Management uses), now carrying `builder_status`/`builder_definition` on every row (harmless to the old frontend, which ignores unknown JSON fields).
2. **Save Draft**: `StrategyEditorComponent` merges in-progress form/canvas edits into the currently-loaded `StrategyDefinition` and emits it; the page's `onSaveDefinition()` calls `PUT /strategies/{name}/definition`, which overwrites only the `builder_definition` column — `config` is never touched, verified directly via HTTP smoke test during Phase 2.
3. **Validate → Mark Ready → Publish**: `validate()`'s success handler calls `this.refresh()` (not a locally-guessed status bump) because the backend's own `/validate` call sets `builder_status=VALIDATED` server-side — the frontend never duplicates that rule. `publish()` bumps the semantic version and creates a `StrategyVersionModel` snapshot *after* flipping `builder_status`, so the snapshot's `builder_status_at_snapshot` always matches what was true the instant it published (a Phase-2 bug fix — the initial implementation snapshotted before the flip).
4. **Deploy/Pause/Resume/Archive**: each is a `POST` that flips `builder_status` and drives the pre-existing `enable()`/`disable()`/`pause_deployment()`/`resume_deployment()` transitions underneath — Deploy and Archive are confirm-gated in `DeploymentPanelComponent` (a nested `ConfirmDialogComponent`), Mark Ready/Publish/Pause/Resume are one-click.
5. **Versions**: `StrategyBuilderComponent` owns `versions`/`versionsLoading`/`versionsBusy` (not the editor) since they're `VersionService` state fetched lazily the first time the Deploy & Versions tab activates (`versionsLoadedFor` guards against refetching for the same strategy). Restore copies a past snapshot back into the current definition and drops to `DRAFT` (a restore is a draft edit); Rollback does the same but re-publishes immediately, keeping `PUBLISHED`/`PAPER_TRADING`/`PAUSED` rather than dropping to `DRAFT` — the more automated of the two actions. Both re-`select()` the strategy by the response's own name afterward so `selectedDefinition()` reflects the restored/rolled-back content.

## Components

| Component | Responsibility |
|---|---|
| `StrategyBuilderComponent` | Page composition, list/editor view-swap, all HTTP-triggering handlers — no business logic of its own |
| `StrategyListComponent` | Sortable table (reuses `DecisionPaginationComponent`) — Clone/Delete gated to `builderDefinition !== null` rows |
| `BuilderStatusBadgeComponent` | Tone-mapped `builder_status` badge — accepts a plain `string` (not the strict `BuilderStatus` union) so `Strategy`'s shared model doesn't have to depend on this feature |
| `CreateStrategyDialogComponent` / `CloneStrategyDialogComponent` | Name/description/category form / new-name form, raw-modal pattern |
| `StrategyEditorComponent` | Tab strip (Overview / Rules / Deploy & Versions), dirty-tracking, Save Draft, forwards every panel's outputs to its own outputs |
| `StrategyMetadataFormComponent` / `MarketSelectionFormComponent` | Reactive forms for the two Overview sections |
| `StrategyCanvasComponent` | Ties together `BlockPaletteComponent` (click-to-add catalog), `RuleBlockCardComponent` (draggable, Move/Clone/Delete/Enable-Disable/Collapse-Expand via `cdkDrag`/`cdkDropList`), and `PropertyPanelComponent` (dynamic param form for the selected block, generated from the rule catalog's field schema) for the Entry/Confirmation/Exit sections |
| `ValidationPanelComponent` | Last `/validate` result — not-yet-validated / valid-success / errors+warnings, plus a "dirty since last validation" hint |
| `DeploymentPanelComponent` | Mark Ready/Publish/Deploy/Pause/Resume/Archive buttons, gated by a `computed()` that exactly mirrors the backend's `_BUILDER_TRANSITIONS`; Deploy/Archive are confirm-gated with the honest not-registered disclosure |
| `VersionHistoryPanelComponent` | Version table, rolling 2-selection Compare (via `VersionService.diff()`), Restore/Rollback (confirm-gated) |

## Extension points — what changes when a backend gap closes

- **A real rule-interpreter bridge ships** (a builder-authored `builder_definition` becomes something the runtime can actually evaluate): only `DeploymentPanelComponent`'s honest-disclosure condition (`strategy.isRegistered`) and its confirm-dialog copy need to change — the Deploy call itself, the `builder_status` lifecycle, and the versioning model all already work end-to-end and need no redesign.
- **Risk Rules / Position Sizing / Trade Management panels are built**: the schema already reserves those keys as optional/empty in `StrategyDefinitionSchema` (backend) and `models/strategy-definition.model.ts` (frontend) — only new editor tabs/components are needed, no migration.
- **The Template gallery ships**: `services/template.service.ts` already has the static catalog scaffolding; only a gallery component and a "start from template" entry point on `StrategyListComponent`/`CreateStrategyDialogComponent` are missing.
- **Import/Export ships**: `toRawStrategyDefinition()`/`toStrategyDefinition()` already round-trip the full JSON shape — export is a client-side `JSON.stringify` of an existing signal, import is a `PUT .../definition` call the service already has.
- **Deploy-to-Live is approved**: a new `deployLive()` method mirroring `deploy()` plus a second confirm-gated button in `DeploymentPanelComponent` — the backend would need its own new "live" transition, since `deploy()` today only ever targets Paper.
