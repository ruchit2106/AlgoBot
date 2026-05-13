from __future__ import annotations
import logging
import time
from datetime import datetime, timedelta

from kiteconnect import KiteConnect

from backtest.backtest_data_worker import BacktestDataWorker
from bus.event_bus import EventBus
from entities.candle import Candle
from entities.trade_tracker import TradeTracker
from engine.workers.event_worker import EventWorker
from engine.workers.strategy_worker import StrategyWorker
from services.chart_service import ChartService
from services.paper_order_service import PaperOrderService
from strategies.base import Strategy

log = logging.getLogger(__name__)

_INTERVAL_MAP: dict[int, str] = {
    60:    "minute",
    180:   "3minute",
    300:   "5minute",
    600:   "10minute",
    900:   "15minute",
    1800:  "30minute",
    3600:  "60minute",
    86400: "day",
}

_CHUNK_DAYS: dict[str, int] = {
    "minute":   60,
    "3minute":  100,
    "5minute":  100,
    "10minute": 100,
    "15minute": 200,
    "30minute": 200,
    "60minute": 400,
    "day":      2000,
}


class BacktestEngine:
    """
    Runs a full production-identical pipeline against historical candles.

    Data flow (same as live):
        BacktestDataWorker  →  [candle channel]  →  StrategyWorker
                                                           │
                                                  [indicator channel]
                                                           │
                                                      EventWorker
                                                      ├── PaperOrderService  (simulated fills)
                                                      └── ChartService       (live chart)

    Candles are emitted one per second so the chart draws in real time.
    Pill chaining ensures all events drain before workers exit:
        BacktestDataWorker  →  stop_candles()
        StrategyWorker      →  forwards None to indicator channel
        EventWorker         →  exits cleanly after last indicator
    """

    def __init__(
        self,
        kite:             KiteConnect,
        cfg,
        strategy:         Strategy,
        instrument_token: int,
        symbol:           str,
        qty:              int,
        candle_minutes:   int,
    ) -> None:
        self._kite           = kite
        self._cfg            = cfg
        self._strategy       = strategy
        self._token          = instrument_token
        self._symbol         = symbol
        self._qty            = qty
        self._candle_minutes = candle_minutes

        candle_seconds = candle_minutes * 60
        interval = _INTERVAL_MAP.get(candle_seconds)
        if not interval:
            raise ValueError(
                f"candle_minutes={candle_minutes} has no matching Kite interval. "
                f"Valid values: {sorted(s // 60 for s in _INTERVAL_MAP.keys())}"
            )
        self._interval = interval

    def run(self, from_date: datetime, to_date: datetime) -> None:
        candles = self._fetch_candles(from_date, to_date)
        if not candles:
            log.warning("No candles fetched. Check symbol, token, and date range.")
            return

        log.info(f"Replaying {len(candles)} candles at 1s per candle...")

        bus       = EventBus()
        tracker   = TradeTracker()
        paper_svc = PaperOrderService(self._symbol, self._strategy.name, self._candle_minutes)
        paper_svc.set_tracker(tracker)
        self._strategy.set_tracker(tracker)
        chart_svc = ChartService(self._symbol, tracker)

        strategy_worker = StrategyWorker(bus, self._strategy)
        event_worker    = EventWorker(bus.subscribe_indicators(), paper_svc, chart_svc)
        data_worker     = BacktestDataWorker(candles, bus, self._cfg.REPLAY_SPEED_S)

        chart_svc.start()
        event_worker.start()
        strategy_worker.start()
        data_worker.start()

        # Main thread drives chart drawing while workers replay candles
        while strategy_worker.is_alive() or event_worker.is_alive():
            chart_svc.process_pending()
            chart_svc.refresh_stats()
            time.sleep(0.05)
        chart_svc.process_pending()  # drain any remainder

        strategy_worker.join()
        event_worker.join()

        paper_svc.squareoff(candles[-1])
        paper_svc.print_report()

        log.info("Backtest complete. Chart is open — press Ctrl+C to exit.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            chart_svc.stop()

    def _fetch_candles(self, from_date: datetime, to_date: datetime) -> list[Candle]:
        chunk_days = _CHUNK_DAYS.get(self._interval, 60)
        candles: list[Candle] = []
        start = from_date

        while start <= to_date:
            end = min(start + timedelta(days=chunk_days), to_date)
            log.info(f"Fetching {self._interval} candles: {start.date()} → {end.date()}")

            raw = self._kite.historical_data(
                instrument_token = self._token,
                from_date        = start,
                to_date          = end,
                interval         = self._interval,
            )
            for r in raw:
                ts = r["date"] if isinstance(r["date"], datetime) else datetime.fromisoformat(str(r["date"]))
                candles.append(Candle(
                    open   = r["open"],
                    high   = r["high"],
                    low    = r["low"],
                    close  = r["close"],
                    ts     = ts,
                    end_ts = ts + timedelta(minutes=self._candle_minutes),
                ))

            start = end + timedelta(seconds=1)

        return candles
