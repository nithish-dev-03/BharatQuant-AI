from dataclasses import dataclass


@dataclass(frozen=True)
class CostModel:
    transaction_cost_bps: float = 10.0  # 0.10% brokerage + statutory taxes approximation
    slippage_bps: float = 5.0  # 0.05% execution slippage approximation

    def apply_entry_slippage(self, price: float) -> float:
        return price * (1.0 + self.slippage_bps / 10_000.0)

    def apply_exit_slippage(self, price: float) -> float:
        return price * (1.0 - self.slippage_bps / 10_000.0)

    def commission(self, notional: float) -> float:
        return notional * (self.transaction_cost_bps / 10_000.0)
