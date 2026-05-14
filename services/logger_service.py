from __future__ import annotations
import json
import logging
from datetime import datetime
from pathlib import Path

from entities.events import IndicatorEvent

log = logging.getLogger(__name__)


class LoggerService:
    """
    Writes a session log as JSON-lines.

    Line 1  : metadata (type=meta) — symbol, strategy, candle size, mode, etc.
    Line 2+ : one candle per line  (type=candle)

    This is everything needed to exactly replay the chart post-session.
    """

    def __init__(self, filepath: str, metadata: dict) -> None:
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        self._file = open(filepath, "w", encoding="utf-8")
        meta_line = {"type": "meta", "session_start": datetime.now().isoformat(), **metadata}
        self._file.write(json.dumps(meta_line) + "\n")
        self._file.flush()
        log.info(f"LoggerService: session log → {filepath}")

    def write(self, event: IndicatorEvent) -> None:
        record = {
            "type":         "candle",
            "ts":           event.candle.ts.isoformat(),
            "open":         event.candle.open,
            "high":         event.candle.high,
            "low":          event.candle.low,
            "close":        event.candle.close,
            "signal":       event.signal.value,
            "qty":          event.qty,
            "cancel_count": len(event.cancel_order_ids),
            "indicators":   event.values,
        }
        self._file.write(json.dumps(record) + "\n")
        self._file.flush()

    def close(self) -> None:
        self._file.close()
        log.info("LoggerService: closed.")
