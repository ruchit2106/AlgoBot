from __future__ import annotations
import logging
import threading

from bus.event_bus import EventBus
from entities.events import IndicatorEvent
from strategies.base import Strategy

log = logging.getLogger(__name__)


class StrategyWorker(threading.Thread):
    """
    Subscribes to candle channel. Calls on_candle() — gets back signal +
    qty + indicators atomically. Publishes IndicatorEvent. Nothing else.
    """

    def __init__(self, bus: EventBus, strategy: Strategy) -> None:
        super().__init__(name="StrategyWorker", daemon=True)
        self._bus      = bus
        self._strategy = strategy
        self._candle_q = bus.subscribe_candles()

    def run(self) -> None:
        log.info("StrategyWorker: started.")
        while True:
            event = self._candle_q.get()

            if event is None:
                self._bus.put_indicator(None)   # chain pill to indicator channel
                break

            result = self._strategy.on_candle(event.candle)

            self._bus.put_indicator(IndicatorEvent(
                candle           = event.candle,
                values           = result.indicators,
                signal           = result.signal,
                qty              = result.qty,
                cancel_order_ids = result.cancel_order_ids,
            ))

        log.info("StrategyWorker: stopped.")
