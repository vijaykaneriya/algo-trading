/** The authoring lifecycle — deliberately distinct from `@features/strategy`'s `StrategyStatus` (INITIALIZING/RUNNING/PAUSED/DISABLED/WAITING), which stays owned entirely by the existing enable/disable/pause/resume actions. See `strategy_registry_service.py`'s module docstring for why these are two separate columns. */
export type BuilderStatus =
  | 'DRAFT'
  | 'VALIDATED'
  | 'READY'
  | 'PUBLISHED'
  | 'PAPER_TRADING'
  | 'PAUSED'
  | 'ARCHIVED'
  | 'DEPRECATED';
