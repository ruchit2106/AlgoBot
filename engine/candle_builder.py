from __future__ import annotations
from datetime import datetime

from entities.candle import Candle


class CandleBuilder:
    """
    Aggregates raw tick LTPs into exchange-time-aligned OHLC candles.

    Candle boundaries are snapped to epoch-based multiples of candle_seconds,
    so 1-min candles always close at 9:15, 9:16 ... regardless of when
    the algo started.

    tick_time should be exchange_timestamp from MODE_FULL ticks.
    Falls back to datetime.now() at the call site if exchange_timestamp
    is unavailable or epoch (handled in DataWorker, not here).
    """

    def __init__(self, candle_seconds: int):
        self._seconds = candle_seconds
        self._open:  float | None    = None
        self._high:  float | None    = None
        self._low:   float | None    = None
        self._close: float | None    = None
        self._start: datetime | None = None

    def on_tick(self, ltp: float, tick_time: datetime) -> Candle | None:
        bucket = self._bucket_start(tick_time)

        if self._start is None:
            self._start = bucket
            self._open  = self._high = self._low = self._close = ltp
            return None

        if bucket < self._start:
            return None  # stale late tick — candle already emitted, drop silently

        if bucket != self._start:
            candle = Candle(
                open   = self._open,
                high   = self._high,
                low    = self._low,
                close  = self._close,
                ts     = self._start,
                end_ts = bucket,
            )
            self._start = bucket
            self._open  = self._high = self._low = self._close = ltp
            return candle

        self._high  = max(self._high, ltp)
        self._low   = min(self._low,  ltp)
        self._close = ltp
        return None

    def reset(self) -> None:
        self._open  = None
        self._high  = None
        self._low   = None
        self._close = None
        self._start = None

    def _bucket_start(self, tick_time: datetime) -> datetime:
        ts = int(tick_time.timestamp())
        return datetime.fromtimestamp((ts // self._seconds) * self._seconds)
