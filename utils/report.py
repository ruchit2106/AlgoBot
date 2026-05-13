from __future__ import annotations
import json
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Trade:
    entry_time:  datetime
    exit_time:   datetime
    entry_price: float
    exit_price:  float
    qty:         int
    direction:   str = field(default="LONG")  # "LONG" or "SHORT"

    @property
    def pnl(self) -> float:
        if self.direction == "SHORT":
            return (self.entry_price - self.exit_price) * self.qty
        return (self.exit_price - self.entry_price) * self.qty


def trades_from_log(lines: list[str], qty: int) -> list[Trade]:
    """
    Reconstruct trades by simulating 3-state position tracking from JSONL candle lines.

    Handles LONG, SHORT, and flip orders (qty*2 crossing zero).
    """
    trades: list[Trade] = []
    net_qty:     int            = 0
    entry_price: float          = 0.0
    entry_time:  datetime | None = None

    for line in lines:
        rec = json.loads(line)
        if rec.get("type") != "candle":
            continue

        signal  = rec.get("signal", "HOLD")
        sig_qty = rec.get("qty", qty)
        close   = rec["close"]
        ts      = datetime.fromisoformat(rec["ts"])

        if signal == "BUY" and sig_qty > 0:
            if net_qty < 0:
                # Covering short
                cover_qty = min(sig_qty, abs(net_qty))
                trades.append(Trade(
                    entry_time  = entry_time,
                    exit_time   = ts,
                    entry_price = entry_price,
                    exit_price  = close,
                    qty         = cover_qty,
                    direction   = "SHORT",
                ))
                remaining = sig_qty - cover_qty
                if remaining > 0:
                    # Flip — going long with excess
                    entry_price = close
                    entry_time  = ts
            else:
                # FLAT → LONG (or adding to long)
                entry_price = close
                entry_time  = ts
            net_qty += sig_qty

        elif signal == "SELL" and sig_qty > 0:
            if net_qty > 0:
                # Closing long
                close_qty = min(sig_qty, net_qty)
                trades.append(Trade(
                    entry_time  = entry_time,
                    exit_time   = ts,
                    entry_price = entry_price,
                    exit_price  = close,
                    qty         = close_qty,
                    direction   = "LONG",
                ))
                remaining = sig_qty - close_qty
                if remaining > 0:
                    # Flip — going short with excess
                    entry_price = close
                    entry_time  = ts
            else:
                # FLAT → SHORT (or adding to short)
                entry_price = close
                entry_time  = ts
            net_qty -= sig_qty

    return trades


def print_report(
    trades:         list[Trade],
    symbol:         str,
    strategy_name:  str = "",
    candle_minutes: int = 0,
) -> None:
    if not trades:
        print("\n  No trades.\n")
        return

    wins   = sum(1 for t in trades if t.pnl > 0)
    losses = sum(1 for t in trades if t.pnl < 0)
    total  = sum(t.pnl for t in trades)
    wr     = wins / len(trades) * 100

    longs  = sum(1 for t in trades if t.direction == "LONG")
    shorts = sum(1 for t in trades if t.direction == "SHORT")

    candle_label = f"{candle_minutes}min" if candle_minutes else ""

    print()
    print("=" * 66)
    print(f"  REPORT  —  {symbol}")
    print("=" * 66)
    if strategy_name:
        print(f"  {'Strategy':<22} {strategy_name}")
    if candle_label:
        print(f"  {'Candle width':<22} {candle_label}")
    print(f"  {'Trades':<22} {len(trades)}  (LONG={longs}  SHORT={shorts})")
    print(f"  {'Wins':<22} {wins}")
    print(f"  {'Losses':<22} {losses}")
    print(f"  {'Win rate':<22} {wr:.1f}%")
    print(f"  {'P&L':<22} ₹{total:+.2f}")
    print("=" * 66)
    print()
    print(f"  {'#':<4} {'Dir':<6} {'Entry':<18} {'Exit':<18} {'Entry@':<10} {'Exit@':<10} {'P&L'}")
    print(f"  {'-'*4} {'-'*5} {'-'*17} {'-'*17} {'-'*9} {'-'*9} {'-'*10}")
    for n, t in enumerate(trades, 1):
        print(
            f"  {n:<4}"
            f" {t.direction:<6}"
            f" {t.entry_time.strftime('%Y-%m-%d %H:%M'):<18}"
            f" {t.exit_time.strftime('%Y-%m-%d %H:%M'):<18}"
            f" {t.entry_price:<10.2f}"
            f" {t.exit_price:<10.2f}"
            f" ₹{t.pnl:+.2f}"
        )
    print()
