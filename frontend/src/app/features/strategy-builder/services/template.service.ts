import { Injectable } from '@angular/core';

import type { StrategyTemplate } from '@features/strategy-builder/models/strategy-template.model';
import { emptyStrategyDefinition } from '@features/strategy-builder/utils/strategy-definition.util';

/**
 * Static, frontend-only catalog — no API call, per the spec's own
 * "Template only. No implementation." instruction. Plumbing only in this
 * step: no `TemplateGalleryComponent` consumes this yet (the Template
 * gallery UI is explicitly deferred — see this feature's README), built
 * now so a future step can wire it up without touching this service.
 */
const TEMPLATES: StrategyTemplate[] = [
  {
    id: 'ema-trend-following',
    name: 'EMA Trend Following',
    description: 'Enter on a fast/slow EMA cross, exit on a fixed target with a trailing stop.',
    category: 'trend',
    definition: {
      ...emptyStrategyDefinition(),
      entryRules: { operator: 'AND', blocks: [{ id: 'entry-1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 9, slowPeriod: 21 } }] },
      exitRules: { blocks: [{ id: 'exit-1', type: 'TRAILING_STOP', enabled: true, order: 0, params: { trailPercent: 1 } }] },
    },
  },
  {
    id: 'orb',
    name: 'Opening Range Breakout',
    description: 'Enter on a price breakout confirmed by volume, exit on a fixed target.',
    category: 'breakout',
    definition: {
      ...emptyStrategyDefinition(),
      entryRules: { operator: 'AND', blocks: [{ id: 'entry-1', type: 'PRICE_BREAKOUT', enabled: true, order: 0, params: { lookbackPeriod: 20, direction: 'ABOVE' } }] },
      confirmationRules: { operator: 'AND', blocks: [{ id: 'confirm-1', type: 'VOLUME_CONFIRMATION', enabled: true, order: 0, params: { minVolume: 100000 } }] },
      exitRules: { blocks: [{ id: 'exit-1', type: 'FIXED_TARGET', enabled: true, order: 0, params: { percent: 2 } }] },
    },
  },
  {
    id: 'vwap-reversal',
    name: 'VWAP Reversal',
    description: 'Enter on a VWAP cross, exit at break-even once in profit.',
    category: 'reversal',
    definition: {
      ...emptyStrategyDefinition(),
      entryRules: { operator: 'AND', blocks: [{ id: 'entry-1', type: 'VWAP', enabled: true, order: 0, params: { direction: 'ABOVE' } }] },
      exitRules: { blocks: [{ id: 'exit-1', type: 'BREAK_EVEN', enabled: true, order: 0, params: { triggerPercent: 1 } }] },
    },
  },
];

@Injectable({ providedIn: 'root' })
export class TemplateService {
  getTemplates(): StrategyTemplate[] {
    return TEMPLATES;
  }

  getTemplate(id: string): StrategyTemplate | undefined {
    return TEMPLATES.find((t) => t.id === id);
  }
}
