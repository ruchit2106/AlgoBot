from __future__ import annotations
import logging
import random

from entities.candle import Candle
from entities.enums.signal import Signal
from entities.strategy_result import StrategyResult
from strategies.base import Strategy

log = logging.getLogger(__name__)


class Dumbo(Strategy):
    """
    DUMBO: Completely random strategy
    """

    def __init__(self, qty: int):
        self._qty = qty

    def _on_candle(self, candle: Candle) -> StrategyResult:
        in_pos = self._tracker.in_position

        if not in_pos:
            signal = Signal.BUY if random.random() > 0.5 else Signal.HOLD
        else:
            signal = Signal.SELL if random.random() > 0.5 else Signal.HOLD

        return StrategyResult(
            signal = signal,
            qty    = self._qty if signal != Signal.HOLD else 0,
        )

    def reset(self) -> None:
        pass
