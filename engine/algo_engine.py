from __future__ import annotations
import logging
import time

from kiteconnect import KiteConnect

from bus.event_bus import EventBus
from engine.workers.data_worker import DataWorker
from engine.workers.strategy_worker import StrategyWorker
from engine.workers.event_worker import EventWorker
from services.logger_service import LoggerService
from entities.trade_tracker import TradeTracker
from strategies.base import Strategy
from services.abstract_order_service import AbstractOrderService
from services.chart_service import ChartService

log = logging.getLogger(__name__)


class AlgoEngine:
    """
    Thin orchestrator. Wires the bus, workers, and shared state.

    Data flow:
        DataWorker  →  [candle channel]  →  StrategyWorker
                                                  │
                                         [indicator channel]
                                                  │
                                            EventWorker
                                            ├── OrderService  (BUY / SELL)
                                            └── ChartService  (every candle)

    Startup order: consumers subscribe first, DataWorker produces last.
    """

    def __init__(
        self,
        kite:             KiteConnect,
        cfg,
        strategy:         Strategy,
        order_svc:        AbstractOrderService,
        symbol:           str,
        exchange:         str,
        instrument_token: int,
        candle_minutes:   int,
        quantity:         int = 0,
    ) -> None:
        self._bus       = EventBus()
        self._order_svc = order_svc

        tracker = TradeTracker()
        order_svc.set_tracker(tracker)
        strategy.set_tracker(tracker)

        self._chart_svc  = ChartService(symbol, tracker)
        self._logger_svc = LoggerService(
            cfg.session_log_path("Live"),
            metadata={
                "mode":           "Live",
                "symbol":         symbol,
                "exchange":       exchange,
                "candle_minutes": candle_minutes,
                "strategy":       strategy.name,
                "qty":            quantity,
            },
        )

        self._strategy_worker = StrategyWorker(self._bus, strategy)
        self._event_worker    = EventWorker(self._bus.subscribe_indicators(), order_svc, self._chart_svc, self._logger_svc)
        self._data_worker     = DataWorker(kite, cfg, instrument_token, symbol, self._bus, order_svc, candle_minutes * 60)

    def start(self) -> None:
        self._chart_svc.start()
        self._event_worker.start()
        self._strategy_worker.start()
        self._data_worker.start()

        log.info("AlgoEngine: all workers running.")
        try:
            while self._strategy_worker.is_alive():
                self._chart_svc.process_pending()
                self._chart_svc.refresh_stats()
                time.sleep(0.05)
            log.info("AlgoEngine: session ended. Chart is open — press Ctrl+C to exit.")
            while True:
                self._chart_svc.process_pending()
                self._chart_svc.refresh_stats()
                time.sleep(0.05)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    def stop(self) -> None:
        self._data_worker.stop()
        self._bus.stop()
        self._strategy_worker.join()
        self._event_worker.join()
        self._chart_svc.stop()
        self._order_svc.print_report()
        log.info("AlgoEngine: shutdown complete.")
