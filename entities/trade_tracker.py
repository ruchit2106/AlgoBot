from __future__ import annotations
import logging
import threading
from dataclasses import dataclass
from datetime import datetime

from entities.enums.order_type import OrderType
from entities.enums.position_state import PositionState

log = logging.getLogger(__name__)


@dataclass
class OrderEntry:
    order_id:   str
    order_type: OrderType
    price:      float
    candle_ts:  datetime
    qty:        int


class TradeTracker:
    """
    Single source of truth for position state and live order state.

    _net_qty > 0  →  LONG   (_net_qty shares held)
    _net_qty == 0 →  FLAT
    _net_qty < 0  →  SHORT  (abs(_net_qty) shares shorted)

    outstanding — orders placed but not yet confirmed by exchange (PENDING)

    Flow (live):
        place_buy(qty)    → outstanding.add(BUY, qty)
        COMPLETE BUY      → _net_qty += entry.qty
        place_sell(qty)   → outstanding.add(SELL, qty)
        COMPLETE SELL     → _net_qty -= entry.qty

    Flow (paper):
        place_buy/sell()  → set_net_qty() directly, bypasses outstanding

    Flip example (LONG → SHORT with qty=2 base):
        place_sell(qty=4) → COMPLETE SELL → _net_qty goes from +2 to -2
    """

    def __init__(self) -> None:
        self._outstanding:     dict[str, OrderEntry] = {}
        self._missed_confirms: set[str]              = set()
        self._net_qty:     int   = 0
        self._entry_price: float = 0.0
        self._trade_count: int   = 0
        self._net_pnl:     float = 0.0
        self._lock = threading.Lock()

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _position_label(qty: int) -> str:
        """Pure function — safe to call inside or outside the lock."""
        if qty > 0:
            return PositionState.LONG.value
        if qty < 0:
            return PositionState.SHORT.value
        return PositionState.FLAT.value

    # ── Position state ────────────────────────────────────────────────────────

    @property
    def position(self) -> PositionState:
        with self._lock:
            if self._net_qty > 0:
                return PositionState.LONG
            if self._net_qty < 0:
                return PositionState.SHORT
            return PositionState.FLAT

    @property
    def net_qty(self) -> int:
        with self._lock:
            return self._net_qty

    @property
    def in_position(self) -> bool:
        with self._lock:
            return self._net_qty != 0

    @property
    def entry_price(self) -> float:
        with self._lock:
            return self._entry_price

    @property
    def trade_count(self) -> int:
        with self._lock:
            return self._trade_count

    @property
    def net_pnl(self) -> float:
        with self._lock:
            return self._net_pnl

    def set_net_qty(self, qty: int, price: float = 0.0) -> None:
        """Direct setter for paper mode — bypasses outstanding."""
        with self._lock:
            old_net = self._net_qty
            delta   = qty - old_net

            if delta > 0 and old_net < 0:
                cover_qty          = min(delta, abs(old_net))
                self._net_pnl     += (self._entry_price - price) * cover_qty
                self._trade_count += 1
            elif delta < 0 and old_net > 0:
                close_qty          = min(abs(delta), old_net)
                self._net_pnl     += (price - self._entry_price) * close_qty
                self._trade_count += 1

            self._net_qty     = qty
            self._entry_price = price if qty != 0 else 0.0
            pos = self._position_label(qty)
        log.info(f"[TRACKER] net_qty={qty}  position={pos}")

    # ── Outstanding orders ────────────────────────────────────────────────────

    def _apply_fill(self, entry: OrderEntry) -> tuple[str, int]:
        """Update net_qty / P&L / trade_count for a confirmed fill.
        MUST be called with self._lock already held."""
        old_net    = self._net_qty
        fill_price = entry.price
        fill_qty   = entry.qty

        if entry.order_type == OrderType.BUY:
            self._net_qty += fill_qty
            if old_net < 0:
                cover_qty          = min(fill_qty, abs(old_net))
                self._net_pnl     += (self._entry_price - fill_price) * cover_qty
                self._trade_count += 1
        elif entry.order_type == OrderType.SELL:
            self._net_qty -= fill_qty
            if old_net > 0:
                close_qty          = min(fill_qty, old_net)
                self._net_pnl     += (fill_price - self._entry_price) * close_qty
                self._trade_count += 1

        self._entry_price = fill_price if self._net_qty != 0 else 0.0
        sign = "+" if entry.order_type == OrderType.BUY else "-"
        return sign, self._net_qty

    def add(self, order_id: str, order_type: OrderType, price: float, candle_ts: datetime, qty: int) -> None:
        entry    = OrderEntry(order_id=order_id, order_type=order_type, price=price, candle_ts=candle_ts, qty=qty)
        deferred = False
        sign = net_after = None
        with self._lock:
            if order_id in self._missed_confirms:
                # COMPLETE arrived before place_order() returned — apply fill now
                self._missed_confirms.discard(order_id)
                sign, net_after = self._apply_fill(entry)
                deferred = True
            else:
                self._outstanding[order_id] = entry

        if deferred:
            log.info(
                f"[TRACKER] DEFERRED CONFIRM  {sign}{qty}  order_id={order_id}"
                f"  net_qty={net_after}  position={self._position_label(net_after)}"
            )
        else:
            log.info(f"[TRACKER] OUTSTANDING  {order_type.value}  order_id={order_id}  @{price:.2f}  qty={qty}")

    def confirm(self, order_id: str) -> None:
        """Called on exchange COMPLETE — adjusts _net_qty and P&L tracking."""
        with self._lock:
            entry = self._outstanding.pop(order_id, None)
            if entry is None:
                # add() hasn't been called yet (HTTP response still in flight)
                self._missed_confirms.add(order_id)
                log.warning(f"[TRACKER] MISSED CONFIRM — order_id={order_id} deferred until add()")
                return
            sign, net_after = self._apply_fill(entry)

        log.info(
            f"[TRACKER] CONFIRM  {sign}{entry.qty}  order_id={order_id}"
            f"  net_qty={net_after}  position={self._position_label(net_after)}"
        )

    def remove(self, order_id: str) -> None:
        """Remove from outstanding (cancel / reject)."""
        with self._lock:
            self._outstanding.pop(order_id, None)
        log.info(f"[TRACKER] REMOVED  order_id={order_id}")

    def pending(self) -> list[OrderEntry]:
        with self._lock:
            return list(self._outstanding.values())
