import { ChangeDetectionStrategy, Component, booleanAttribute, computed, effect, inject, input, output, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { ButtonComponent } from '@shared/components/button/button.component';
import { ConfirmDialogComponent } from '@shared/components/confirm-dialog/confirm-dialog.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import type { RiskConfig } from '@features/risk-center/models/risk-config.model';
import type { RiskConfigDiffEntry } from '@features/risk-center/utils/risk-config-diff.util';
import { diffRiskConfig } from '@features/risk-center/utils/risk-config-diff.util';

interface RiskConfigFormValue {
  maxOpenPositions: number;
  maxDailyLoss: number;
  maxRiskPerTradePercent: number;
  maxQuantity: number;
  cooldownMinutes: number;
  maxDailyTrades: number;
  tradingHoursStart: string;
  tradingHoursEnd: string;
  marketOpenTime: string;
  marketCloseTime: string;
  marketTradingDaysCsv: string;
  maxDailyProfit: number;
  maxDrawdownPercent: number;
  maxPortfolioExposurePercent: number;
  maxCapitalAllocationPercent: number;
  maxOpenOrders: number;
  maxLots: number;
  maxCapitalPerTrade: number;
  minPremium: number;
  maxPremium: number;
  allowedInstrumentsCsv: string;
  blockedInstrumentsCsv: string;
  marginBufferPercent: number;
  maxMarginUsagePercent: number;
  marginWarningThresholdPercent: number;
  maxExposurePerInstrument: number;
  maxExposurePerUnderlying: number;
  maxPremiumExposure: number;
  exposureWarningThresholdPercent: number;
  maxConsecutiveLosses: number;
  maxConsecutiveWins: number;
  intradayOnly: boolean;
  squareOffTime: string;
  squareOffBufferMinutes: number;
  weeklyExpiryTradingAllowed: boolean;
  monthlyExpiryTradingAllowed: boolean;
}

function toCsv(values: (string | number)[]): string {
  return values.join(',');
}

function parseNumberCsv(csv: string): number[] {
  return csv
    .split(',')
    .map((s) => s.trim())
    .filter((s) => s.length > 0)
    .map(Number)
    .filter((n) => !Number.isNaN(n));
}

function parseStringCsv(csv: string): string[] {
  return csv
    .split(',')
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function toFormValue(config: RiskConfig): RiskConfigFormValue {
  return {
    maxOpenPositions: config.maxOpenPositions,
    maxDailyLoss: config.maxDailyLoss,
    maxRiskPerTradePercent: config.maxRiskPerTradePercent,
    maxQuantity: config.maxQuantity,
    cooldownMinutes: config.cooldownMinutes,
    maxDailyTrades: config.maxDailyTrades,
    tradingHoursStart: config.tradingHoursStart,
    tradingHoursEnd: config.tradingHoursEnd,
    marketOpenTime: config.marketOpenTime,
    marketCloseTime: config.marketCloseTime,
    marketTradingDaysCsv: toCsv(config.marketTradingDays),
    maxDailyProfit: config.maxDailyProfit,
    maxDrawdownPercent: config.maxDrawdownPercent,
    maxPortfolioExposurePercent: config.maxPortfolioExposurePercent,
    maxCapitalAllocationPercent: config.maxCapitalAllocationPercent,
    maxOpenOrders: config.maxOpenOrders,
    maxLots: config.maxLots,
    maxCapitalPerTrade: config.maxCapitalPerTrade,
    minPremium: config.minPremium,
    maxPremium: config.maxPremium,
    allowedInstrumentsCsv: toCsv(config.allowedInstruments),
    blockedInstrumentsCsv: toCsv(config.blockedInstruments),
    marginBufferPercent: config.marginBufferPercent,
    maxMarginUsagePercent: config.maxMarginUsagePercent,
    marginWarningThresholdPercent: config.marginWarningThresholdPercent,
    maxExposurePerInstrument: config.maxExposurePerInstrument,
    maxExposurePerUnderlying: config.maxExposurePerUnderlying,
    maxPremiumExposure: config.maxPremiumExposure,
    exposureWarningThresholdPercent: config.exposureWarningThresholdPercent,
    maxConsecutiveLosses: config.maxConsecutiveLosses,
    maxConsecutiveWins: config.maxConsecutiveWins,
    intradayOnly: config.intradayOnly,
    squareOffTime: config.squareOffTime,
    squareOffBufferMinutes: config.squareOffBufferMinutes,
    weeklyExpiryTradingAllowed: config.weeklyExpiryTradingAllowed,
    monthlyExpiryTradingAllowed: config.monthlyExpiryTradingAllowed,
  };
}

function fromFormValue(value: RiskConfigFormValue): RiskConfig {
  return {
    maxOpenPositions: value.maxOpenPositions,
    maxDailyLoss: value.maxDailyLoss,
    maxRiskPerTradePercent: value.maxRiskPerTradePercent,
    maxQuantity: value.maxQuantity,
    cooldownMinutes: value.cooldownMinutes,
    maxDailyTrades: value.maxDailyTrades,
    tradingHoursStart: value.tradingHoursStart,
    tradingHoursEnd: value.tradingHoursEnd,
    marketOpenTime: value.marketOpenTime,
    marketCloseTime: value.marketCloseTime,
    marketTradingDays: parseNumberCsv(value.marketTradingDaysCsv),
    maxDailyProfit: value.maxDailyProfit,
    maxDrawdownPercent: value.maxDrawdownPercent,
    maxPortfolioExposurePercent: value.maxPortfolioExposurePercent,
    maxCapitalAllocationPercent: value.maxCapitalAllocationPercent,
    maxOpenOrders: value.maxOpenOrders,
    maxLots: value.maxLots,
    maxCapitalPerTrade: value.maxCapitalPerTrade,
    minPremium: value.minPremium,
    maxPremium: value.maxPremium,
    allowedInstruments: parseStringCsv(value.allowedInstrumentsCsv),
    blockedInstruments: parseStringCsv(value.blockedInstrumentsCsv),
    marginBufferPercent: value.marginBufferPercent,
    maxMarginUsagePercent: value.maxMarginUsagePercent,
    marginWarningThresholdPercent: value.marginWarningThresholdPercent,
    maxExposurePerInstrument: value.maxExposurePerInstrument,
    maxExposurePerUnderlying: value.maxExposurePerUnderlying,
    maxPremiumExposure: value.maxPremiumExposure,
    exposureWarningThresholdPercent: value.exposureWarningThresholdPercent,
    maxConsecutiveLosses: value.maxConsecutiveLosses,
    maxConsecutiveWins: value.maxConsecutiveWins,
    intradayOnly: value.intradayOnly,
    squareOffTime: value.squareOffTime,
    squareOffBufferMinutes: value.squareOffBufferMinutes,
    weeklyExpiryTradingAllowed: value.weeklyExpiryTradingAllowed,
    monthlyExpiryTradingAllowed: value.monthlyExpiryTradingAllowed,
  };
}

/**
 * `POST /risk/config` mutates a shared in-memory config IMMEDIATELY —
 * no audit call, no dry-run, no rollback endpoint. "Save Changes" NEVER
 * calls the service directly: it computes a diff, opens
 * `ConfirmDialogComponent` with a before/after list, and only emits
 * `confirmedSave` (which the page wires to
 * `RiskCenterService.submitConfigUpdate()`) once the operator explicitly
 * confirms. This is the first Reactive Forms usage in this codebase —
 * a standard Angular pattern, not a new abstraction invented for this feature.
 */
@Component({
  selector: 'app-configuration-tab',
  standalone: true,
  imports: [ReactiveFormsModule, ButtonComponent, ConfirmDialogComponent, SkeletonLoaderComponent],
  templateUrl: './configuration-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ConfigurationTabComponent {
  readonly config = input<RiskConfig | null>(null);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly submitting = input(false, { transform: booleanAttribute });

  readonly confirmedSave = output<Partial<RiskConfig>>();

  private readonly fb = inject(NonNullableFormBuilder);

  private originalConfig: RiskConfig | null = null;

  protected readonly form = this.fb.group({
    maxOpenPositions: this.fb.control(0, { validators: [Validators.required, Validators.min(0)] }),
    maxDailyLoss: this.fb.control(0, { validators: [Validators.required, Validators.min(0)] }),
    maxRiskPerTradePercent: this.fb.control(0),
    maxQuantity: this.fb.control(0),
    cooldownMinutes: this.fb.control(0),
    maxDailyTrades: this.fb.control(0),
    tradingHoursStart: this.fb.control(''),
    tradingHoursEnd: this.fb.control(''),
    marketOpenTime: this.fb.control(''),
    marketCloseTime: this.fb.control(''),
    marketTradingDaysCsv: this.fb.control(''),
    maxDailyProfit: this.fb.control(0),
    maxDrawdownPercent: this.fb.control(0),
    maxPortfolioExposurePercent: this.fb.control(0),
    maxCapitalAllocationPercent: this.fb.control(0),
    maxOpenOrders: this.fb.control(0),
    maxLots: this.fb.control(0),
    maxCapitalPerTrade: this.fb.control(0),
    minPremium: this.fb.control(0),
    maxPremium: this.fb.control(0),
    allowedInstrumentsCsv: this.fb.control(''),
    blockedInstrumentsCsv: this.fb.control(''),
    marginBufferPercent: this.fb.control(0),
    maxMarginUsagePercent: this.fb.control(0),
    marginWarningThresholdPercent: this.fb.control(0),
    maxExposurePerInstrument: this.fb.control(0),
    maxExposurePerUnderlying: this.fb.control(0),
    maxPremiumExposure: this.fb.control(0),
    exposureWarningThresholdPercent: this.fb.control(0),
    maxConsecutiveLosses: this.fb.control(0),
    maxConsecutiveWins: this.fb.control(0),
    intradayOnly: this.fb.control(false),
    squareOffTime: this.fb.control(''),
    squareOffBufferMinutes: this.fb.control(0),
    weeklyExpiryTradingAllowed: this.fb.control(false),
    monthlyExpiryTradingAllowed: this.fb.control(false),
  });

  protected readonly confirmVisible = signal(false);
  protected readonly pendingEntries = signal<RiskConfigDiffEntry[]>([]);
  protected readonly confirmMessage = computed(() => {
    const entries = this.pendingEntries();
    const changes = entries.map((e) => `${e.label}: ${e.before} → ${e.after}`).join('; ');
    return `Changes take effect immediately — no dry-run, staging, rollback, or audit trail. ${entries.length} field(s) changed: ${changes}`;
  });
  private pendingPatch: Partial<RiskConfig> = {};

  constructor() {
    effect(() => {
      const config = this.config();
      if (config) {
        this.originalConfig = config;
        this.form.reset(toFormValue(config));
      }
    });
  }

  protected onSaveClicked(): void {
    if (!this.originalConfig || this.form.invalid) return;
    const edited = fromFormValue(this.form.getRawValue());
    const { patch, entries } = diffRiskConfig(this.originalConfig, edited);
    if (entries.length === 0) return;
    this.pendingPatch = patch;
    this.pendingEntries.set(entries);
    this.confirmVisible.set(true);
  }

  protected onConfirmed(): void {
    this.confirmVisible.set(false);
    this.confirmedSave.emit(this.pendingPatch);
  }

  protected onCancelled(): void {
    this.confirmVisible.set(false);
  }
}
