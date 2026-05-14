"""
Replay a past trading session from a session log file.

Usage:
    python replay.py <log_file>               # uses Config.REPLAY_SPEED_S
    python replay.py <log_file> <speed_secs>  # e.g. 0.05 for faster, 0 for instant
"""
from __future__ import annotations
import json
import sys
import time
from datetime import datetime, timedelta

from config.config import Config
from entities.candle import Candle
from entities.enums.signal import Signal
from entities.events import IndicatorEvent
from entities.trade_tracker import TradeTracker
from services.chart_service import ChartService
from utils.report import trades_from_log, print_report


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python replay.py <log_file> [speed_secs]")
        sys.exit(1)

    filepath = sys.argv[1]
    speed    = float(sys.argv[2]) if len(sys.argv) > 2 else Config.REPLAY_SPEED_S

    with open(filepath, encoding="utf-8") as f:
        lines = f.readlines()

    if not lines:
        print("Log file is empty.")
        sys.exit(1)

    meta          = json.loads(lines[0])
    symbol        = meta.get("symbol", "UNKNOWN")
    strategy      = meta.get("strategy", "")
    mode          = meta.get("mode", "")
    candle_min    = meta.get("candle_minutes", 0)
    session_start = meta.get("session_start", "")
    qty           = meta.get("qty", 0)

    candle_lines = [l for l in lines[1:] if l.strip()]

    print()
    print("=" * 50)
    print(f"  Replaying session log")
    print(f"  Symbol    : {symbol}")
    print(f"  Strategy  : {strategy}")
    print(f"  Mode      : {mode}")
    print(f"  Candle    : {candle_min}min")
    print(f"  Started   : {session_start}")
    print(f"  Candles   : {len(candle_lines)}")
    print(f"  Speed     : {speed}s per candle")
    print("=" * 50)
    print()

    tracker   = TradeTracker()
    chart_svc = ChartService(symbol, tracker)
    chart_svc.start()

    for raw in candle_lines:
        rec = json.loads(raw)

        ts = datetime.fromisoformat(rec["ts"])
        candle = Candle(
            open   = rec["open"],
            high   = rec["high"],
            low    = rec["low"],
            close  = rec["close"],
            ts     = ts,
            end_ts = ts + timedelta(minutes=candle_min),
        )
        sig_val = rec.get("signal", "HOLD")
        sig_qty = rec.get("qty", 0)
        if sig_val == "BUY" and sig_qty > 0:
            tracker.set_net_qty(tracker.net_qty + sig_qty, rec["close"])
        elif sig_val == "SELL" and sig_qty > 0:
            tracker.set_net_qty(tracker.net_qty - sig_qty, rec["close"])

        event = IndicatorEvent(
            candle           = candle,
            values           = rec.get("indicators", {}),
            signal           = Signal(sig_val),
            qty              = sig_qty,
            cancel_order_ids = ["x"] * rec.get("cancel_count", 0),
        )

        chart_svc.update(event)
        chart_svc.process_pending()
        chart_svc.refresh_stats()

        if speed > 0:
            time.sleep(speed)

    print("Replay complete. Chart is open — press Ctrl+C to exit.")
    try:
        while True:
            chart_svc.process_pending()
            chart_svc.refresh_stats()
            time.sleep(0.05)
    except KeyboardInterrupt:
        chart_svc.stop()

    if qty > 0:
        trades = trades_from_log(candle_lines, qty)
        print_report(trades, symbol, strategy, candle_min)


if __name__ == "__main__":
    main()
