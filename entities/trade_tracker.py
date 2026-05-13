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
        self._outstanding: dict[str, OrderEntry] = {}
        self._net_qty: int = 0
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

    def set_net_qty(self, qty: int) -> None:
        """Direct setter for paper mode — bypasses outstanding."""
        with self._lock:
            self._net_qty = qty
            pos = self._position_label(qty)
        log.info(f"[TRACKER] net_qty={qty}  position={pos}")

    # ── Outstanding orders ────────────────────────────────────────────────────

    def add(self, order_id: str, order_type: OrderType, price: float, candle_ts: datetime, qty: int) -> None:
        with self._lock:
            self._outstanding[order_id] = OrderEntry(
                order_id   = order_id,
                order_type = order_type,
                price      = price,
                candle_ts  = candle_ts,
                qty        = qty,
            )
        log.info(f"[TRACKER] OUTSTANDING  {order_type.value}  order_id={order_id}  @{price:.2f}  qty={qty}")

    def confirm(self, order_id: str) -> None:
        """Called on exchange COMPLETE — adjusts _net_qty by entry.qty."""
        with self._lock:
            entry = self._outstanding.pop(order_id, None)
            if entry is None:
                return
            if entry.order_type == OrderType.BUY:
                self._net_qty += entry.qty
            elif entry.order_type == OrderType.SELL:
                self._net_qty -= entry.qty
            net_after = self._net_qty

        sign = "+" if entry.order_type == OrderType.BUY else "-"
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
