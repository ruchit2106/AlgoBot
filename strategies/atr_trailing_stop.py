from __future__ import annotations
import logging

from entities.candle import Candle
from entities.enums.position_state import PositionState
from entities.enums.signal import Signal
from entities.strategy_result import StrategyResult
from strategies.base import Strategy

log = logging.getLogger(__name__)


class ATRTrailingStop(Strategy):
    """
    ATR Trailing Stop strategy using Wilder's ATR smoothing.

    The trailing stop is a single line that:
      - In uptrend  : stop = close - ATR × multiplier  (ratchets up, never falls)
      - In downtrend: stop = close + ATR × multiplier  (ratchets down, never rises)

    BUY  : CROSS(C, ATR_STOP)  — close crosses above the trailing stop
    SELL : CROSS(ATR_STOP, C)  — close crosses below the trailing stop

    FLAT  + BUY  → BUY  qty      (FLAT → LONG)
    FLAT  + SELL → SELL qty      (FLAT → SHORT)
    LONG  + SELL → SELL qty×2   (flip)
    SHORT + BUY  → BUY  qty×2   (flip)

    Chart: ATR_STOP plotted on price chart (yellow).
    Warm-up: period + 1 candles (first candle pair seeds prev_close).
    """

    def __init__(self, period: int, multiplier: float, qty: int) -> None:
        self._period     = period
        self._multiplier = multiplier
        self._qty        = qty
        self._reset_state()

    @property
    def name(self) -> str:
        return f"ATRTrailingStop({self._period},{self._multiplier})"

    def reset(self) -> None:
        self._reset_state()

    def _on_candle(self, candle: Candle) -> StrategyResult:
        high  = candle.high
        low   = candle.low
        close = candle.close

        if self._prev_close is None:
            self._prev_close = close
            log.info(f"[{candle.ts.strftime('%H:%M:%S')}]  ATRTrailingStop: waiting for first candle pair")
            return StrategyResult()

        prev_close = self._prev_close
        tr = max(
            high - low,
            abs(high - prev_close),
            abs(low  - prev_close),
        )
        self._prev_close = close
        self._candle_count += 1

        # ── ATR via Wilder's smoothing ────────────────────────────────────────
        if self._candle_count <= self._period:
            self._tr_buf.append(tr)
            if self._candle_count < self._period:
                log.info(
                    f"[{candle.ts.strftime('%H:%M:%S')}]  Warming up ATR:"
                    f" {self._candle_count}/{self._period}"
                )
                return StrategyResult()
            self._atr = sum(self._tr_buf) / self._period
        else:
            self._atr = (self._atr * (self._period - 1) + tr) / self._period

        atr   = self._atr
        nLoss = atr * self._multiplier

        # ── Trailing stop ratchet ─────────────────────────────────────────────
        prev_trail = self._trail

        if prev_trail is None:
            trail = close - nLoss
        elif close > prev_trail:
            trail = max(close - nLoss, prev_trail)   # uptrend — only move up
        else:
            trail = min(close + nLoss, prev_trail)   # downtrend — only move down

        self._trail = trail

        ind = {f"ATR_STOP({self._period})": trail}

        log.info(
            f"[{candle.ts.strftime('%H:%M:%S')}]"
            f"  close={close:.2f}  ATR={atr:.4f}  ATR_STOP={trail:.2f}"
            f"  [{self._tracker.position.value if hasattr(self, '_tracker') and self._tracker else 'N/A'}]"
        )

        if prev_trail is None:
            return StrategyResult(indicators=ind)

        # ── Crossover signals ─────────────────────────────────────────────────
        # CROSS(C, ATR_STOP) — close crosses above trailing stop
        buy_signal  = prev_close <= prev_trail and close > trail
        # CROSS(ATR_STOP, C) — close crosses below trailing stop
        sell_signal = prev_trail <= prev_close and trail > close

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
        self._prev_close:   float | None = None
        self._candle_count: int          = 0
        self._tr_buf:       list[float]  = []
        self._atr:          float        = 0.0
        self._trail:        float | None = None
