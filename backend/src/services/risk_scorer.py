"""
services/risk_scorer.py

RiskScorer — the spec's "Risk Score": a normalized 0-100 read of how
much headroom remains across five categories (margin, exposure,
drawdown, daily limits, open-position count), weighted by
RiskManagerConfig's weight_* fields — same structural-factor, configurable-
weight design as ConfidenceScorer (Step 10.8) and ContextScorer (Step
10.7). 100 means comfortable headroom everywhere; a low score means the
account is close to one or more configured caps even if THIS particular
trade still gets APPROVED — that's exactly the gap RISK_WARNING/MARGIN_LOW
events are for (see RiskManager._check_warnings).

Every factor degrades gracefully when its underlying config value is at
the "disabled" sentinel (see RiskManagerConfig) — an unconfigured limit
contributes full headroom (1.0), not an artificial penalty, consistent
with "nothing new activates itself until configured."
"""

from src.domain.entities.risk import RiskContext, TradeRequest
from src.services.risk_manager_config import RiskManagerConfig

_DISABLED_THRESHOLD = 10**11  # anything at/above RiskManagerConfig's "effectively unlimited" sentinel


class RiskScorer:
    def score(self, request: TradeRequest, context: RiskContext, config: RiskManagerConfig) -> float:
        factors = {
            "margin": self._margin_factor(request, context),
            "exposure": self._exposure_factor(context, config),
            "drawdown": self._drawdown_factor(context, config),
            "daily_limits": self._daily_limits_factor(context, config),
            "position_count": self._position_factor(context, config),
        }
        weights = {
            "margin": config.weight_margin,
            "exposure": config.weight_exposure,
            "drawdown": config.weight_drawdown,
            "daily_limits": config.weight_daily_limits,
            "position_count": config.weight_position_count,
        }

        total_weight = sum(weights.values())
        if total_weight <= 0:
            total_weight = len(weights)
            weights = dict.fromkeys(weights, 1.0)

        return round(sum(weights[k] * factors[k] for k in factors) / total_weight * 100, 2)

    @staticmethod
    def _margin_factor(request: TradeRequest, context: RiskContext) -> float:
        if context.net_worth <= 0:
            return 0.0
        cost = request.reference_price * request.quantity
        remaining_after = context.available_margin - cost
        return max(0.0, min(1.0, remaining_after / context.net_worth))

    @staticmethod
    def _exposure_factor(context: RiskContext, config: RiskManagerConfig) -> float:
        if config.max_portfolio_exposure_percent >= _DISABLED_THRESHOLD or context.net_worth <= 0:
            return 1.0
        exposure_percent = context.total_position_notional / context.net_worth * 100
        return max(0.0, min(1.0, 1 - exposure_percent / config.max_portfolio_exposure_percent))

    @staticmethod
    def _drawdown_factor(context: RiskContext, config: RiskManagerConfig) -> float:
        if config.max_drawdown_percent >= _DISABLED_THRESHOLD or context.daily_peak_equity <= 0:
            return 1.0
        drawdown_percent = max(0.0, (context.daily_peak_equity - context.net_worth) / context.daily_peak_equity * 100)
        return max(0.0, min(1.0, 1 - drawdown_percent / config.max_drawdown_percent))

    @staticmethod
    def _daily_limits_factor(context: RiskContext, config: RiskManagerConfig) -> float:
        loss_factor = 1.0
        if config.max_daily_loss > 0:
            loss_used = max(0.0, -context.realised_pnl_today)
            loss_factor = max(0.0, min(1.0, 1 - loss_used / config.max_daily_loss))

        streak_factor = 1.0
        if config.max_consecutive_losses < _DISABLED_THRESHOLD:
            streak_factor = max(0.0, min(1.0, 1 - context.consecutive_losses / config.max_consecutive_losses))

        return (loss_factor + streak_factor) / 2

    @staticmethod
    def _position_factor(context: RiskContext, config: RiskManagerConfig) -> float:
        if config.max_open_positions <= 0:
            return 0.0
        return max(0.0, min(1.0, 1 - context.open_positions_count / config.max_open_positions))
