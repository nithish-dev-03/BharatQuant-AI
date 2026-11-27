from dataclasses import dataclass


@dataclass
class PortfolioState:
    initial_capital: float
    cash: float
    position_qty: int = 0
    entry_price: float = 0.0
    entry_time: str = ""
    entry_costs: float = 0.0

    def market_value(self, mark_price: float) -> float:
        return self.cash + (self.position_qty * mark_price)
