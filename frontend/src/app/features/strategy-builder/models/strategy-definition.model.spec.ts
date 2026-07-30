import { toRawStrategyDefinition, toStrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import { buildRawStrategyDefinition } from '@features/strategy-builder/testing/strategy-builder.testing';

describe('strategy-definition.model mappers', () => {
  it('maps every snake_case field to its camelCase equivalent', () => {
    const raw = buildRawStrategyDefinition();
    const definition = toStrategyDefinition(raw);

    expect(definition.metadata.supportedExchanges).toEqual(raw.metadata.supported_exchanges);
    expect(definition.metadata.paperEnabled).toBe(raw.metadata.paper_enabled);
    expect(definition.metadata.liveEnabled).toBe(raw.metadata.live_enabled);
    expect(definition.marketSelection.instrumentType).toBe(raw.market_selection.instrument_type);
    expect(definition.marketSelection.scannerSource).toBe(raw.market_selection.scanner_source);
    expect(definition.marketSelection.tradingSession).toBe(raw.market_selection.trading_session);
    expect(definition.marketSelection.allowedDays).toEqual(raw.market_selection.allowed_days);
    expect(definition.marketSelection.marketContext).toBe(raw.market_selection.market_context);
    expect(definition.entryRules).toEqual(raw.entry_rules);
    expect(definition.confirmationRules).toEqual(raw.confirmation_rules);
    expect(definition.exitRules).toEqual(raw.exit_rules);
  });

  it('round-trips through toRawStrategyDefinition() unchanged', () => {
    const raw = buildRawStrategyDefinition();
    const roundTripped = toRawStrategyDefinition(toStrategyDefinition(raw));
    expect(roundTripped).toEqual(raw);
  });
});
