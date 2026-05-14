from __future__ import annotations
import logging

from entities.candle import Candle
from entities.enums.position_state import PositionState
from entities.enums.signal import Signal
from entities.strategy_result import StrategyResult
from strategies.base import Strategy

log = logging.getLogger(__name__)

_ADX_THRESHOLD = 25.0


class ADXDICrossover(Strategy):
    """
    Trend-following strategy using +DI, -DI and ADX.

    Entry rules (ADX must be above threshold — confirms a trend exists):
        FLAT  + +DI crosses above -DI + ADX > threshold  →  BUY  qty      (FLAT → LONG)
        FLAT  + -DI crosses above +DI + ADX > threshold  →  SELL qty      (FLAT → SHORT)

    Exit / flip rules:
        LONG  + -DI crosses above +DI                    →  SELL qty×2    (LONG → SHORT)
        SHORT + +DI crosses above -DI                    →  BUY  qty×2    (SHORT → LONG)

    Indicators published each candle (for chart):
        +DI, -DI, ADX  (None during warm-up)

    Warm-up: period + smoothing_period candles required before first valid signal.
    Wilder's smoothing (RMA) is used for TR/+DM/-DM and DX — not regular EMA.
    """

    def __init__(self, period: int, smoothing_period: int, qty: int) -> None:
        self._period        = period
        self._smoothing_period = smoothing_period
        self._qty           = qty

        self._reset_state()

    # ── Strategy interface ────────────────────────────────────────────────────

    @property
    def name(self) -> str:
        return f"ADXDICrossover({self._period},{self._smoothing_period})"

    def reset(self) -> None:
        self._reset_state()

    # ── Core logic ────────────────────────────────────────────────────────────

    def _on_candle(self, candle: Candle) -> StrategyResult:
        high  = candle.high
        low   = candle.low
        close = candle.close

        # Need a previous candle to compute DM / TR
        if self._prev_close is None:
            self._prev_high  = high
            self._prev_low   = low
            self._prev_close = close
            log.info(f"[{candle.ts.strftime('%H:%M')}]  ADXDICrossover: waiting for first candle pair")
            return StrategyResult()

        # ── Step 1: True Range ────────────────────────────────────────────────
        tr = max(
            high - low,
            abs(high - self._prev_close),
            abs(low  - self._prev_close),
        )

        # ── Step 2: Directional Movement ──────────────────────────────────────
        up_move   = high - self._prev_high
        down_move = self._prev_low - low

        plus_dm  = up_move   if up_move > down_move and up_move > 0   else 0.0
        minus_dm = down_move if down_move > up_move and down_move > 0 else 0.0

        self._prev_high  = high
        self._prev_low   = low
        self._prev_close = close

        self._candle_count += 1

        # ── Step 3: Wilder warm-up buffers ────────────────────────────────────
        if self._candle_count <= self._period:
            self._tr_buf.append(tr)
            self._plus_dm_buf.append(plus_dm)
            self._minus_dm_buf.append(minus_dm)

            if self._candle_count < self._period:
                log.info(
                    f"[{candle.ts.strftime('%H:%M')}]  Warming up DI:"
                    f" {self._candle_count}/{self._period}"
                )
                return StrategyResult()

            # First Wilder sum — initialise smoothed values
            self._smoothed_tr       = sum(self._tr_buf)
            self._smoothed_plus_dm  = sum(self._plus_dm_buf)
            self._smoothed_minus_dm = sum(self._minus_dm_buf)

        else:
            # Wilder's smoothing: S = S_prev - S_prev/N + current
            self._smoothed_tr       = self._smoothed_tr       - self._smoothed_tr       / self._period + tr
            self._smoothed_plus_dm  = self._smoothed_plus_dm  - self._smoothed_plus_dm  / self._period + plus_dm
            self._smoothed_minus_dm = self._smoothed_minus_dm - self._smoothed_minus_dm / self._period + minus_dm

        # ── Step 4: +DI and -DI ───────────────────────────────────────────────
        if self._smoothed_tr == 0:
            return StrategyResult()

        plus_di  = 100.0 * self._smoothed_plus_dm  / self._smoothed_tr
        minus_di = 100.0 * self._smoothed_minus_dm / self._smoothed_tr

        # ── Step 5: DX ────────────────────────────────────────────────────────
        di_sum  = plus_di + minus_di
        dx      = 100.0 * abs(plus_di - minus_di) / di_sum if di_sum != 0 else 0.0

        # ── Step 6: ADX via Wilder's smoothing ───────────────────────────────
        self._dx_count += 1

        if self._dx_count <= self._smoothing_period:
            self._dx_buf.append(dx)

            if self._dx_count < self._smoothing_period:
                log.info(
                    f"[{candle.ts.strftime('%H:%M')}]  Warming up ADX:"
                    f" {self._dx_count}/{self._smoothing_period}"
                    f"  +DI={plus_di:.2f}  -DI={minus_di:.2f}"
                )
                self._prev_plus_di  = plus_di
                self._prev_minus_di = minus_di
                return StrategyResult(indicators={"+DI": plus_di, "-DI": minus_di})

            self._smoothed_adx = sum(self._dx_buf) / self._smoothing_period

        else:
            self._smoothed_adx = (self._smoothed_adx * (self._smoothing_period - 1) + dx) / self._smoothing_period

        adx = self._smoothed_adx
        ind = {"+DI": plus_di, "-DI": minus_di, "ADX": adx}

        log.info(
            f"[{candle.ts.strftime('%H:%M')}]"
            f"  +DI={plus_di:.2f}  -DI={minus_di:.2f}  ADX={adx:.2f}"
            f"  [{self._tracker.position.value if hasattr(self, '_tracker') and self._tracker else 'N/A'}]"
        )

        # ── Step 7: Crossover detection + signal ─────────────────────────────
        prev_plus_di  = self._prev_plus_di
        prev_minus_di = self._prev_minus_di

        self._prev_plus_di  = plus_di
        self._prev_minus_di = minus_di

        if prev_plus_di is None or prev_minus_di is None:
            return StrategyResult(indicators=ind)

        plus_crossed_above  = prev_plus_di  <= prev_minus_di and plus_di  > minus_di
        minus_crossed_above = prev_minus_di <= prev_plus_di  and minus_di > plus_di

        position = self._tracker.position if hasattr(self, "_tracker") and self._tracker else PositionState.FLAT

        if position == PositionState.FLAT:
            if plus_crossed_above and adx > _ADX_THRESHOLD:
                return StrategyResult(signal=Signal.BUY,  qty=self._qty,     indicators=ind)
            if minus_crossed_above and adx > _ADX_THRESHOLD:
                return StrategyResult(signal=Signal.SELL, qty=self._qty,     indicators=ind)

        elif position == PositionState.LONG:
            if minus_crossed_above:
                return StrategyResult(signal=Signal.SELL, qty=self._qty * 2, indicators=ind)

        elif position == PositionState.SHORT:
            if plus_crossed_above:
                return StrategyResult(signal=Signal.BUY,  qty=self._qty * 2, indicators=ind)

        return StrategyResult(indicators=ind)

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _reset_state(self) -> None:
        self._prev_high:  float | None = None
        self._prev_low:   float | None = None
        self._prev_close: float | None = None

        self._candle_count: int = 0
        self._tr_buf:       list[float] = []
        self._plus_dm_buf:  list[float] = []
        self._minus_dm_buf: list[float] = []

        self._smoothed_tr:       float = 0.0
        self._smoothed_plus_dm:  float = 0.0
        self._smoothed_minus_dm: float = 0.0

        self._dx_count:     int = 0
        self._dx_buf:       list[float] = []
        self._smoothed_adx: float = 0.0

        self._prev_plus_di:  float | None = None
        self._prev_minus_di: float | None = None
