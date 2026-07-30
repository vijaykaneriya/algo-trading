import {
  labelForMarketWatchStatus,
  marketWatchStatus,
  toneForInstrumentStatus,
  toneForMarketWatchStatus,
  toneForPriceChange,
  toneToBadgeVariant,
} from '@features/market-watch/utils/market-watch-tone.util';

describe('toneForInstrumentStatus', () => {
  it('maps active/inactive/expired to success/warning/neutral', () => {
    expect(toneForInstrumentStatus('active')).toBe('success');
    expect(toneForInstrumentStatus('inactive')).toBe('warning');
    expect(toneForInstrumentStatus('expired')).toBe('neutral');
  });
});

describe('toneForPriceChange', () => {
  it('maps positive/negative/zero to success/danger/neutral', () => {
    expect(toneForPriceChange(5)).toBe('success');
    expect(toneForPriceChange(-5)).toBe('danger');
    expect(toneForPriceChange(0)).toBe('neutral');
  });

  it('treats null (no data) as neutral, distinct from an actual zero change', () => {
    expect(toneForPriceChange(null)).toBe('neutral');
  });
});

describe('marketWatchStatus', () => {
  it('maps every open-session state to "open"', () => {
    for (const session of ['OPENING', 'MORNING', 'MID_SESSION', 'AFTERNOON', 'CLOSING'] as const) {
      expect(marketWatchStatus(session)).toBe('open');
    }
  });

  it('maps PRE_OPEN and POST_MARKET to their own statuses', () => {
    expect(marketWatchStatus('PRE_OPEN')).toBe('pre-open');
    expect(marketWatchStatus('POST_MARKET')).toBe('post-market');
  });

  it('maps null/undefined to unknown — "holiday" is never produced (no backend holiday calendar exists)', () => {
    expect(marketWatchStatus(null)).toBe('unknown');
    expect(marketWatchStatus(undefined)).toBe('unknown');
  });
});

describe('labelForMarketWatchStatus / toneForMarketWatchStatus', () => {
  it('produces a human label and tone for every status', () => {
    expect(labelForMarketWatchStatus('open')).toBe('Market Open');
    expect(toneForMarketWatchStatus('open')).toBe('success');
    expect(labelForMarketWatchStatus('holiday')).toBe('Holiday');
    expect(toneForMarketWatchStatus('unknown')).toBe('neutral');
  });
});

describe('toneToBadgeVariant', () => {
  it('maps every StatusTone to a BadgeVariant, with neutral mapping to secondary', () => {
    expect(toneToBadgeVariant('success')).toBe('success');
    expect(toneToBadgeVariant('neutral')).toBe('secondary');
    expect(toneToBadgeVariant('danger')).toBe('danger');
  });
});
