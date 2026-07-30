"""
domain/entities/strategy_config.py

StrategyConfig — the operator-tunable parameters for one registered
strategy. Persisted as the JSON blob on StrategyModel.config (see
infrastructure/database/models/trading.py); `enabled` deliberately isn't
a field here — StrategyModel.is_active / StrategyStatus already own
that, and duplicating it into the JSON blob would create two sources of
truth for the same fact.
"""

from dataclasses import dataclass, asdict


@dataclass
class StrategyConfig:
    priority: int = 0
    max_positions: int = 1
    max_trades_per_day: int = 5
    trading_session: str = "ANY"
    risk_profile: str = "STANDARD"
    cooldown_seconds: int = 300
    execution_mode: str = "PAPER"

    @classmethod
    def from_dict(cls, data: dict) -> "StrategyConfig":
        """Ignores unknown keys and fills gaps with defaults — tolerant of a config blob written by an older field set."""
        known = {field for field in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})

    def to_dict(self) -> dict:
        return asdict(self)
