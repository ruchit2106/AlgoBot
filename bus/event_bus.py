from __future__ import annotations
import queue
import threading

from entities.events import CandleEvent, IndicatorEvent


class EventBus:
    """
    In-process, thread-safe, fan-out event bus.

    Two channels:
      - Candle channel   : DataWorker publishes, any number of workers subscribe
      - Indicator channel: StrategyWorker publishes, any number of workers subscribe

    Each subscriber gets its own dedicated queue — full fan-out.
    Poison pill (None) on stop() unblocks every subscriber cleanly.

    To add a new subscriber:
        q = bus.subscribe_candles()     # or subscribe_indicators()
        Pass q to your new worker. Done. Nothing else changes.
    """

    def __init__(self) -> None:
        self._candle_subs:    list[queue.Queue] = []
        self._indicator_subs: list[queue.Queue] = []
        self._lock = threading.Lock()   # guards both subscriber lists

    # ── Candle channel ────────────────────────────────────────────────────────

    def subscribe_candles(self) -> queue.Queue[CandleEvent | None]:
        q: queue.Queue[CandleEvent | None] = queue.Queue()
        with self._lock:
            self._candle_subs.append(q)
        return q

    def put_candle(self, event: CandleEvent) -> None:
        with self._lock:
            subs = list(self._candle_subs)
        for q in subs:
            q.put(event)

    # ── Indicator channel ─────────────────────────────────────────────────────

    def subscribe_indicators(self) -> queue.Queue[IndicatorEvent | None]:
        q: queue.Queue[IndicatorEvent | None] = queue.Queue()
        with self._lock:
            self._indicator_subs.append(q)
        return q

    def put_indicator(self, event: IndicatorEvent) -> None:
        with self._lock:
            subs = list(self._indicator_subs)
        for q in subs:
            q.put(event)

    # ── Shutdown ─────────────────────────────────────────────────────────────

    def stop_candles(self) -> None:
        """Poison-pill the candle channel only. StrategyWorker will forward to indicators."""
        with self._lock:
            subs = list(self._candle_subs)
        for q in subs:
            q.put(None)

    def stop(self) -> None:
        """Poison-pill all channels (live shutdown — both workers exit immediately)."""
        with self._lock:
            candle_subs    = list(self._candle_subs)
            indicator_subs = list(self._indicator_subs)
        for q in candle_subs:
            q.put(None)
        for q in indicator_subs:
            q.put(None)
