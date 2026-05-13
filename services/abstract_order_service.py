from __future__ import annotations
from abc import ABC, abstractmethod

from entities.candle import Candle
from entities.trade_tracker import TradeTracker


class AbstractOrderService(ABC):
    @abstractmethod
    def set_tracker(self, tracker: TradeTracker) -> None: ...

    @abstractmethod
    def place_buy(self, candle: Candle, qty: int) -> None: ...

    @abstractmethod
    def place_sell(self, candle: Candle, qty: int) -> None: ...

    @abstractmethod
    def cancel(self, order_id: str) -> None: ...

    @abstractmethod
    def on_order_update(self, order: dict) -> None: ...

    def squareoff(self, candle: Candle) -> None:
        """Force-close open position. No-op for live trading."""

    def print_report(self) -> None:
        """Print end-of-session report. No-op for live trading."""
