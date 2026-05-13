from __future__ import annotations
import logging
import queue
import threading

from entities.enums.signal import Signal
from services.logger_service import LoggerService
from services.abstract_order_service import AbstractOrderService
from services.chart_service import ChartService

log = logging.getLogger(__name__)


class EventWorker(threading.Thread):
    """
    Subscribes to the indicator channel. For every IndicatorEvent:
        1. Cancels stale pending orders first  (cancel_order_ids)
        2. Places order if signal is BUY or SELL  (with qty)
        3. Updates chart
        4. Writes to session log if provided

    Cancels always run before new orders — stale orders are cleared
    before acting on the new candle's signal.
    """

    def __init__(
        self,
        indicator_q:    queue.Queue,
        order_svc:      AbstractOrderService,
        chart_svc:      ChartService,
        logger_service: LoggerService | None = None,
    ) -> None:
        super().__init__(name="EventWorker", daemon=True)
        self._q              = indicator_q
        self._order_svc      = order_svc
        self._chart_svc      = chart_svc
        self._logger_service = logger_service

    def run(self) -> None:
        log.info("EventWorker: started.")

        while True:
            event = self._q.get()

            if event is None:
                break

            # Cancels first — clear stale pending orders before new signal
            for order_id in (event.cancel_order_ids or []):
                self._order_svc.cancel(order_id)

            # Place order
            if event.signal == Signal.BUY:
                self._order_svc.place_buy(event.candle, event.qty)
            elif event.signal == Signal.SELL:
                self._order_svc.place_sell(event.candle, event.qty)

            # Chart update after orders
            self._chart_svc.update(event)

            if self._logger_service:
                self._logger_service.write(event)

        if self._logger_service:
            self._logger_service.close()

        log.info("EventWorker: stopped.")
