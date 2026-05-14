from __future__ import annotations
import logging

from datetime import datetime

from kiteconnect import KiteConnect, KiteTicker

from bus.event_bus import EventBus
from config.config import Config
from engine.candle_builder import CandleBuilder
from entities.events import CandleEvent
from services.order_service import OrderService

log = logging.getLogger(__name__)


class DataWorker:
    """
    Wraps KiteTicker. Not a Thread — KiteTicker manages its own WebSocket thread.

    Owns CandleBuilder: raw ticks are an implementation detail. The rest of the
    system only ever sees completed CandleEvents on the bus.

    on_order_update is routed directly to OrderService — TradeTracker is
    thread-safe so no bus round-trip needed.
    """

    def __init__(
        self,
        kite:             KiteConnect,
        cfg,
        instrument_token: int,
        symbol:           str,
        bus:              EventBus,
        order_svc:        OrderService,
        candle_seconds:   int,
    ) -> None:
        self._token     = instrument_token
        self._symbol    = symbol
        self._bus       = bus
        self._order_svc = order_svc
        self._builder   = CandleBuilder(candle_seconds)

        self._session_ended = False

        self._kws = KiteTicker(cfg.API_KEY, kite.access_token)
        self._kws.on_connect      = self._on_connect
        self._kws.on_ticks        = self._on_ticks
        self._kws.on_close        = self._on_close
        self._kws.on_error        = self._on_error
        self._kws.on_order_update = lambda ws, order: self._order_svc.on_order_update(order)

    def start(self) -> None:
        log.info(f"DataWorker: connecting WebSocket for {self._symbol}...")
        self._kws.connect(threaded=True)

    def stop(self) -> None:
        self._kws.close()
        log.info("DataWorker: WebSocket stopped.")

    def _on_connect(self, ws, response) -> None:
        ws.subscribe([self._token])
        ws.set_mode(ws.MODE_FULL, [self._token])
        log.info(f"DataWorker: subscribed {self._symbol}  token={self._token}")

    def _on_ticks(self, ws, ticks: list) -> None:
        if self._session_ended:
            return

        for tick in ticks:
            if tick["instrument_token"] != self._token:
                continue
            ltp       = tick["last_price"]
            tick_time = tick.get("exchange_timestamp")
            if not isinstance(tick_time, datetime) or tick_time.year == 1970:
                tick_time = datetime.now()

            if tick_time.time() < Config.MARKET_OPEN_TIME:
                continue  # pre-market / weekend / holiday — drop silently

            if tick_time.time() > Config.MARKET_CLOSE_TIME:
                log.info("DataWorker: market closed at 15:30 — ending session.")
                self._session_ended = True
                self._bus.stop()
                return

            candle = self._builder.on_tick(ltp, tick_time)
            if candle is not None:
                self._bus.put_candle(CandleEvent(candle))

    def _on_close(self, ws, code, reason) -> None:
        log.warning(f"DataWorker: WebSocket closed — {code}: {reason}")
        self._builder.reset()
        self._bus.stop()

    def _on_error(self, ws, code, reason) -> None:
        log.error(f"DataWorker: WebSocket error — {code}: {reason}")
