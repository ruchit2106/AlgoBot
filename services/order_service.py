from __future__ import annotations
import logging

from kiteconnect import KiteConnect

from entities.candle import Candle
from entities.trade_tracker import TradeTracker
from entities.enums.order_type import OrderType
from services.abstract_order_service import AbstractOrderService

log = logging.getLogger(__name__)


class OrderService(AbstractOrderService):
    def __init__(self, kite: KiteConnect, cfg, symbol: str, exchange: str = "NSE"):
        self._kite     = kite
        self._cfg      = cfg
        self._symbol   = symbol
        self._exchange = exchange
        self._tracker: TradeTracker | None = None

    def set_tracker(self, tracker: TradeTracker) -> None:
        self._tracker = tracker

    def place_buy(self, candle: Candle, qty: int) -> None:
        price = candle.close
        try:
            order_id = self._kite.place_order(
                variety          = self._kite.VARIETY_REGULAR,
                exchange         = self._exchange,
                tradingsymbol    = self._symbol,
                transaction_type = self._kite.TRANSACTION_TYPE_BUY,
                quantity         = qty,
                order_type       = self._kite.ORDER_TYPE_LIMIT,
                product          = self._cfg.PRODUCT,
                price            = price,
            )
            if self._tracker:
                self._tracker.add(str(order_id), OrderType.BUY, price, candle.ts, qty)
            log.info(f"BUY {qty}x {self._symbol}  @{price:.2f}  order_id={order_id}")
        except Exception as e:
            log.error(f"BUY failed: {e}")

    def place_sell(self, candle: Candle, qty: int) -> None:
        price = candle.close
        try:
            order_id = self._kite.place_order(
                variety          = self._kite.VARIETY_REGULAR,
                exchange         = self._exchange,
                tradingsymbol    = self._symbol,
                transaction_type = self._kite.TRANSACTION_TYPE_SELL,
                quantity         = qty,
                order_type       = self._kite.ORDER_TYPE_LIMIT,
                product          = self._cfg.PRODUCT,
                price            = price,
            )
            if self._tracker:
                self._tracker.add(str(order_id), OrderType.SELL, price, candle.ts, qty)
            log.info(f"SELL {qty}x {self._symbol}  @{price:.2f}  order_id={order_id}")
        except Exception as e:
            log.error(f"SELL failed: {e}")

    def cancel(self, order_id: str) -> None:
        try:
            self._kite.cancel_order(
                variety  = self._kite.VARIETY_REGULAR,
                order_id = order_id,
            )
            log.info(f"CANCEL  order_id={order_id}")
        except Exception as e:
            log.error(f"CANCEL failed for order_id={order_id}: {e}")

    def on_order_update(self, order: dict) -> None:
        order_id  = order.get("order_id")
        status    = order.get("status")
        symbol    = order.get("tradingsymbol")
        filled    = order.get("filled_quantity")
        avg_price = order.get("average_price")
        txn_type  = order.get("transaction_type")

        if status == "COMPLETE":
            if self._tracker and order_id:
                self._tracker.confirm(str(order_id))
            log.info(
                f"[ORDER COMPLETE]  {txn_type} {filled}x {symbol} "
                f"@ ₹{avg_price}  order_id={order_id}"
            )
        elif status == "REJECTED":
            if self._tracker and order_id:
                self._tracker.remove(str(order_id))
            log.error(
                f"[ORDER REJECTED]  {txn_type} {symbol}  "
                f"reason={order.get('status_message')}  order_id={order_id}"
            )
        elif status == "CANCELLED":
            if self._tracker and order_id:
                self._tracker.remove(str(order_id))
            log.info(f"[ORDER CANCELLED]  {symbol}  order_id={order_id}")
        else:
            log.debug(f"[ORDER UPDATE]  {symbol}  status={status}  order_id={order_id}")
