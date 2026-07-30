import { TemplateService } from '@features/strategy-builder/services/template.service';

describe('TemplateService', () => {
  let service: TemplateService;

  beforeEach(() => {
    service = new TemplateService();
  });

  it('returns a non-empty static catalog', () => {
    const templates = service.getTemplates();
    expect(templates.length).toBeGreaterThan(0);
  });

  it('every template has at least one entry rule and one exit rule', () => {
    for (const template of service.getTemplates()) {
      expect(template.definition.entryRules.blocks.length).toBeGreaterThan(0);
      expect(template.definition.exitRules.blocks.length).toBeGreaterThan(0);
    }
  });

  it('getTemplate returns the matching template by id', () => {
    const template = service.getTemplate('ema-trend-following');
    expect(template?.name).toBe('EMA Trend Following');
  });

  it('getTemplate returns undefined for an unknown id', () => {
    expect(service.getTemplate('does-not-exist')).toBeUndefined();
  });
});
