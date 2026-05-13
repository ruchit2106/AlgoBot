from __future__ import annotations
import logging
from datetime import datetime

from entities.candle import Candle
from entities.enums.position_state import PositionState
from entities.trade_tracker import TradeTracker
from services.abstract_order_service import AbstractOrderService
from utils.report import Trade, print_report

log = logging.getLogger(__name__)


class PaperOrderService(AbstractOrderService):
    """
    Drop-in replacement for OrderService in backtest/paper mode.
    No Kite API calls — fills are simulated instantly at the signal candle's close.

    Supports 3-state positions (LONG / FLAT / SHORT) via _net_qty.

    Flip example (base qty=1):
        BUY  qty=1  FLAT→LONG   — record nothing, store entry
        SELL qty=2  LONG→SHORT  — record LONG trade (qty 1), store SHORT entry (qty 1)
        BUY  qty=2  SHORT→LONG  — record SHORT trade (qty 1), store LONG entry (qty 1)
        SELL qty=1  LONG→FLAT   — record LONG trade (qty 1)
    """

    def __init__(self, symbol: str, strategy_name: str = "", candle_minutes: int = 0) -> None:
        self._symbol         = symbol
        self._strategy_name  = strategy_name
        self._candle_minutes = candle_minutes
        self._tracker: TradeTracker | None = None
        self._trades:  list[Trade] = []
        self._entry_price: float           = 0.0
        self._entry_time:  datetime | None = None

    def set_tracker(self, tracker: TradeTracker) -> None:
        self._tracker = tracker

    # ── Order simulation ──────────────────────────────────────────────────────

    def place_buy(self, candle: Candle, qty: int) -> None:
        net   = self._tracker.net_qty if self._tracker else 0
        close = candle.close

        if net < 0:
            # Covering part or all of a short position
            cover_qty = min(qty, abs(net))
            trade = Trade(
                entry_time  = self._entry_time,
                exit_time   = candle.ts,
                entry_price = self._entry_price,
                exit_price  = close,
                qty         = cover_qty,
                direction   = "SHORT",
            )
            self._trades.append(trade)
            log.info(
                f"[PAPER] BUY (cover SHORT) {cover_qty}x {self._symbol}"
                f"  @{close:.2f}  pnl=₹{trade.pnl:+.2f}"
            )
            remaining = qty - cover_qty
            if remaining > 0:
                # Flip into long with the excess qty
                self._entry_price = close
                self._entry_time  = candle.ts
                log.info(f"[PAPER] BUY (open LONG)  {remaining}x {self._symbol}  @{close:.2f}")
        else:
            # Opening or adding to long
            self._entry_price = close
            self._entry_time  = candle.ts
            log.info(f"[PAPER] BUY {qty}x {self._symbol}  @{close:.2f}")

        if self._tracker:
            self._tracker.set_net_qty(net + qty, close)

    def place_sell(self, candle: Candle, qty: int) -> None:
        net   = self._tracker.net_qty if self._tracker else 0
        close = candle.close

        if net > 0:
            # Closing part or all of a long position
            close_qty = min(qty, net)
            trade = Trade(
                entry_time  = self._entry_time,
                exit_time   = candle.ts,
                entry_price = self._entry_price,
                exit_price  = close,
                qty         = close_qty,
                direction   = "LONG",
            )
            self._trades.append(trade)
            log.info(
                f"[PAPER] SELL (close LONG) {close_qty}x {self._symbol}"
                f"  @{close:.2f}  pnl=₹{trade.pnl:+.2f}"
            )
            remaining = qty - close_qty
            if remaining > 0:
                # Flip into short with the excess qty
                self._entry_price = close
                self._entry_time  = candle.ts
                log.info(f"[PAPER] SELL (open SHORT) {remaining}x {self._symbol}  @{close:.2f}")
        else:
            # Opening or adding to short
            self._entry_price = close
            self._entry_time  = candle.ts
            log.info(f"[PAPER] SELL {qty}x {self._symbol}  @{close:.2f}")

        if self._tracker:
            self._tracker.set_net_qty(net - qty, close)

    def squareoff(self, candle: Candle) -> None:
        if self._tracker is None:
            return
        position = self._tracker.position
        net      = self._tracker.net_qty
        if position == PositionState.LONG:
            self.place_sell(candle, net)
            log.info("[PAPER] End-of-data squareoff (LONG → FLAT).")
        elif position == PositionState.SHORT:
            self.place_buy(candle, abs(net))
            log.info("[PAPER] End-of-data squareoff (SHORT → FLAT).")

    def cancel(self, order_id: str) -> None:
        pass

    def on_order_update(self, order: dict) -> None:
        pass

    def print_report(self) -> None:
        print_report(self._trades, self._symbol, self._strategy_name, self._candle_minutes)
