from __future__ import annotations
import logging
from collections import deque

from entities.candle import Candle
from entities.enums.position_state import PositionState
from entities.enums.signal import Signal
from entities.strategy_result import StrategyResult
from strategies.base import Strategy

log = logging.getLogger(__name__)


class SMACrossover(Strategy):
    """
    Single SMA strategy on candle close prices.  3-state position aware.

    FLAT:
        close > SMA  →  BUY  qty      (FLAT → LONG)
        close < SMA  →  SELL qty      (FLAT → SHORT)
    LONG:
        close < SMA  →  SELL qty*2    (LONG → SHORT flip)
    SHORT:
        close > SMA  →  BUY  qty*2    (SHORT → LONG flip)
    """

    def __init__(self, period: int, qty: int):
        self._period  = period
        self._qty     = qty
        self._history: deque[float] = deque(maxlen=period)

    @property
    def name(self) -> str:
        return f"SMA({self._period})"

    def _on_candle(self, candle: Candle) -> StrategyResult:
        close = candle.close
        self._history.append(close)

        if len(self._history) < self._period:
            log.info(
                f"  [{candle.ts.strftime('%Y-%m-%d %H:%M')}]"
                f"  Warming up: {len(self._history)}/{self._period} candles"
                f"  close={close:.2f}"
            )
            return StrategyResult()

        sma      = sum(self._history) / self._period
        position = self._tracker.position
        ind      = {f"SMA({self._period})": sma}

        log.info(
            f"[{candle.ts.strftime('%H:%M')}]"
            f"  close={close:.2f}  SMA({self._period})={sma:.2f}"
            f"  [{position.value}]"
        )
        # Original version with flips — more aggressive, more realistic
        # if position == PositionState.FLAT:
        #     if close > sma:
        #         return StrategyResult(signal=Signal.BUY,  qty=self._qty,     indicators=ind)
        #     elif close < sma:
        #         return StrategyResult(signal=Signal.SELL, qty=self._qty,     indicators=ind)

        # elif position == PositionState.LONG:
        #     if close < sma:
        #         return StrategyResult(signal=Signal.SELL, qty=self._qty * 2, indicators=ind)

        # elif position == PositionState.SHORT:
        #     if close > sma:
        #         return StrategyResult(signal=Signal.BUY,  qty=self._qty * 2, indicators=ind)

        # return StrategyResult(indicators=ind)

        # Modified version without flips — more conservative, more calmer
        if position == PositionState.FLAT:
            if close > sma:
                return StrategyResult(signal=Signal.BUY,  qty=self._qty,     indicators=ind)
            elif close < sma:
                return StrategyResult(signal=Signal.SELL, qty=self._qty,     indicators=ind)

        elif position == PositionState.LONG:
            if close < sma:
                return StrategyResult(signal=Signal.SELL, qty=self._qty * 1, indicators=ind)

        elif position == PositionState.SHORT:
            if close > sma:
                return StrategyResult(signal=Signal.BUY,  qty=self._qty * 1, indicators=ind)

        return StrategyResult(indicators=ind)

    def reset(self) -> None:
        self._history.clear()
