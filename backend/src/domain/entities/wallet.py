"""
domain/entities/wallet.py

WalletSnapshot — the read-model IBroker.get_wallet() returns.

All 8 fields are independently meaningful (see PaperBroker for how they're
derived without any risk of drifting out of sync with each other):
  current_balance   = initial_capital + realised_profit - total_charges
  available_margin  = current_balance - blocked_margin
  net_worth         = current_balance + unrealised_profit
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WalletSnapshot:
    initial_capital: float
    current_balance: float
    available_margin: float
    blocked_margin: float
    realised_profit: float
    unrealised_profit: float
    total_charges: float
    net_worth: float
