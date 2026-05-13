from __future__ import annotations
import logging
import threading
import time

from bus.event_bus import EventBus
from entities.candle import Candle
from entities.events import CandleEvent

log = logging.getLogger(__name__)


class BacktestDataWorker(threading.Thread):
    """
    Replays historical candles onto the candle channel at a fixed interval,
    then drains the pipeline with a poison pill.

    StrategyWorker receives the pill and forwards it to the indicator channel,
    so EventWorker only exits after processing every indicator — no data loss.
    """

    def __init__(
        self,
        candles:    list[Candle],
        bus:        EventBus,
        interval_s: float = 1.0,
    ) -> None:
        super().__init__(name="BacktestDataWorker", daemon=True)
        self._candles   = candles
        self._bus       = bus
        self._interval  = interval_s

    def run(self) -> None:
        log.info(f"BacktestDataWorker: replaying {len(self._candles)} candles ({self._interval}s each).")
        for candle in self._candles:
            self._bus.put_candle(CandleEvent(candle))
            time.sleep(self._interval)
        self._bus.stop_candles()
        log.info("BacktestDataWorker: replay complete.")
