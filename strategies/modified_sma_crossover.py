from __future__ import annotations
import logging
from collections import deque

from entities.candle import Candle
from entities.enums.position_state import PositionState
from entities.enums.signal import Signal
from entities.strategy_result import StrategyResult
from strategies.base import Strategy

log = logging.getLogger(__name__)


class ModifiedSMACrossover(Strategy):
    """
    Two-SMA crossover strategy.

    BUY  : SMA(fast) crosses above SMA(slow)  — CROSS(SMA_fast, SMA_slow)
    SELL : SMA(slow) crosses above SMA(fast)  — CROSS(SMA_slow, SMA_fast)

    FLAT  + BUY  condition  →  BUY  qty      (FLAT → LONG)
    FLAT  + SELL condition  →  SELL qty      (FLAT → SHORT)
    LONG  + SELL condition  →  SELL qty×2    (LONG → SHORT flip)
    SHORT + BUY  condition  →  BUY  qty×2    (SHORT → LONG flip)
    """

    def __init__(self, fast_period: int, slow_period: int, qty: int) -> None:
        self._fast_period = fast_period
        self._slow_period = slow_period
        self._qty         = qty
        self._reset_state()

    @property
    def name(self) -> str:
        return f"ModifiedSMA({self._fast_period},{self._slow_period})"

    def reset(self) -> None:
        self._reset_state()

    def _on_candle(self, candle: Candle) -> StrategyResult:
        close = candle.close

        self._history_fast.append(close)
        self._history_slow.append(close)

        if len(self._history_slow) < self._slow_period:
            log.info(
                f"[{candle.ts.strftime('%H:%M')}]  Warming up:"
                f" {len(self._history_slow)}/{self._slow_period}"
            )
            return StrategyResult()

        sma_fast = sum(self._history_fast) / self._fast_period
        sma_slow = sum(self._history_slow) / self._slow_period
        ind      = {
            f"SMA({self._fast_period})": sma_fast,
            f"SMA({self._slow_period})": sma_slow,
        }

        log.info(
            f"[{candle.ts.strftime('%H:%M')}]"
            f"  close={close:.2f}"
            f"  SMA({self._fast_period})={sma_fast:.2f}"
            f"  SMA({self._slow_period})={sma_slow:.2f}"
            f"  [{self._tracker.position.value if hasattr(self, '_tracker') and self._tracker else 'N/A'}]"
        )

        prev_sma_fast = self._prev_sma_fast
        prev_sma_slow = self._prev_sma_slow

        self._prev_sma_fast = sma_fast
        self._prev_sma_slow = sma_slow

        if prev_sma_fast is None or prev_sma_slow is None:
            return StrategyResult(indicators=ind)

        # CROSS(SMA_fast, SMA_slow) — fast crosses above slow
        buy_signal  = prev_sma_fast <= prev_sma_slow and sma_fast > sma_slow
        # CROSS(SMA_slow, SMA_fast) — slow crosses above fast
        sell_signal = prev_sma_slow <= prev_sma_fast and sma_slow > sma_fast

        position = self._tracker.position if hasattr(self, "_tracker") and self._tracker else PositionState.FLAT

        if position == PositionState.FLAT:
            if buy_signal:
                return StrategyResult(signal=Signal.BUY,  qty=self._qty,     indicators=ind)
            if sell_signal:
                return StrategyResult(signal=Signal.SELL, qty=self._qty,     indicators=ind)

        elif position == PositionState.LONG:
            if sell_signal:
                return StrategyResult(signal=Signal.SELL, qty=self._qty * 2, indicators=ind)

        elif position == PositionState.SHORT:
            if buy_signal:
                return StrategyResult(signal=Signal.BUY,  qty=self._qty * 2, indicators=ind)

        return StrategyResult(indicators=ind)

    def _reset_state(self) -> None:
        self._history_fast: deque[float] = deque(maxlen=self._fast_period)
        self._history_slow: deque[float] = deque(maxlen=self._slow_period)
        self._prev_sma_fast: float | None = None
        self._prev_sma_slow: float | None = None
