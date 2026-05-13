from __future__ import annotations
from abc import ABC, abstractmethod

from config.config import Config
from entities.candle import Candle
from entities.enums.signal import Signal
from entities.strategy_result import StrategyResult
from entities.trade_tracker import TradeTracker


class Strategy(ABC):
    """
    Base class for all candle-based trading strategies.

    on_candle() is the public entry point:
      1. Cancel guard  — optimistically removes all pending orders
      2. Squareoff     — if candle.end_ts >= Config.SQUAREOFF_TIME:
                         close position, block new orders.
                         _on_candle() still runs so indicators keep flowing.
      3. _on_candle()  — actual strategy logic
    """

    def set_tracker(self, tracker: TradeTracker) -> None:
        self._tracker = tracker

    @property
    def name(self) -> str:
        return type(self).__name__

    def on_candle(self, candle: Candle) -> StrategyResult:
        cancel_ids: list[str] = []

        if hasattr(self, "_tracker") and self._tracker is not None:
            for entry in self._tracker.pending():
                cancel_ids.append(entry.order_id)
                self._tracker.remove(entry.order_id)  # optimistic removal

        result = self._on_candle(candle)

        if candle.end_ts.time() >= Config.SQUAREOFF_TIME:
            sq_signal, sq_qty = self._squareoff()
            return StrategyResult(
                signal           = sq_signal,
                qty              = sq_qty,
                indicators       = result.indicators,
                cancel_order_ids = cancel_ids,
            )

        return StrategyResult(
            signal           = result.signal,
            qty              = result.qty,
            indicators       = result.indicators,
            cancel_order_ids = cancel_ids,
        )

    def _squareoff(self) -> tuple[Signal, int]:
        """Single net_qty read — signal and qty derived atomically."""
        if not (hasattr(self, "_tracker") and self._tracker is not None):
            return Signal.HOLD, 0
        net = self._tracker.net_qty   # one read, one lock
        if net > 0:
            return Signal.SELL, net
        if net < 0:
            return Signal.BUY, abs(net)
        return Signal.HOLD, 0  # already flat / already squared off

    @abstractmethod
    def _on_candle(self, candle: Candle) -> StrategyResult:
        ...

    @abstractmethod
    def reset(self) -> None:
        ...
