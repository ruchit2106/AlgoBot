from __future__ import annotations
import json
import logging
import queue

import pandas as pd
from lightweight_charts import Chart

from entities.events import IndicatorEvent
from entities.enums.signal import Signal

log = logging.getLogger(__name__)

# Named indicator colours — fallback cycles through the list by creation order
_NAMED_COLORS: dict[str, str] = {
    "+DI":    "#26a69a",  # green
    "-DI":    "#ef5350",  # red
    "ADX":    "#ffffff",  # white
    "SMA_ADX": "#f5a623", # orange
}
_COLOR_CYCLE = ["#ffffff", "#26a69a", "#ef5350", "#f5a623"]

_OSCILLATOR_INDICATORS: frozenset[str] = frozenset({"+DI", "-DI", "ADX", "SMA_ADX"})
_OSCILLATOR_PREFIXES:   frozenset[str] = frozenset({"ATR("})

# Prefix → color for any indicator whose name starts with the key
_PREFIX_COLORS: dict[str, str] = {
    "ATR(":      "#ffffff",  # white  — oscillator scale
    "ATR_STOP(": "#ffeb3b",  # yellow — price chart overlay
}


def _is_oscillator(name: str) -> bool:
    return name in _OSCILLATOR_INDICATORS or any(name.startswith(p) for p in _OSCILLATOR_PREFIXES)


def _indicator_color(name: str, index: int) -> str:
    if name in _NAMED_COLORS:
        return _NAMED_COLORS[name]
    for prefix, color in _PREFIX_COLORS.items():
        if name.startswith(prefix):
            return color
    return _COLOR_CYCLE[index % len(_COLOR_CYCLE)]


class ChartService:
    """
    Owns the lightweight-charts Chart instance.

    Thread-safety: update() is called from worker threads — it only enqueues.
    All actual chart drawing happens in process_pending(), which MUST be called
    from the main thread (lightweight-charts requirement).

    Time: 'YYYY-MM-DD HH:MM:SS' strings throughout — avoids int-nanosecond
    and timezone ambiguity. Markers bypass the Python wrapper and call
    JS setMarkers() directly so the time format matches the series exactly.
    """

    def __init__(self, symbol: str, tracker=None) -> None:
        self._symbol   = symbol
        self._tracker  = tracker
        self._chart: Chart | None = None
        self._lines:   dict[str, object] = {}
        self._queue:   queue.Queue[IndicatorEvent] = queue.Queue()
        self._candle_initialized = False
        self._markers: list[dict] = []

    def start(self) -> None:
        self._chart = Chart(toolbox=True)
        self._chart.layout(background_color="#131722")
        self._chart.candle_style(
            up_color          = "#26a69a",
            down_color        = "#ef5350",
            border_up_color   = "#26a69a",
            border_down_color = "#ef5350",
            wick_up_color     = "#26a69a",
            wick_down_color   = "#ef5350",
        )
        self._chart.watermark(self._symbol)
        self._chart.show(block=False)

        if self._tracker is not None:
            self._chart.run_script("""
                var d = document.createElement('div');
                d.id = 'chart-stats-overlay';
                d.style.cssText = 'position:fixed;top:8px;left:50%;transform:translateX(-50%);color:#d1d4dc;font-size:12px;font-family:monospace;z-index:999;pointer-events:none;background:rgba(19,23,34,0.75);padding:3px 10px;border-radius:4px;';
                document.body.appendChild(d);
            """)

        log.info("ChartService: chart opened.")

    def update(self, event: IndicatorEvent) -> None:
        """Thread-safe: enqueue only. Call process_pending() from main thread to draw."""
        self._queue.put(event)

    def process_pending(self) -> None:
        """Drain the queue and draw. Must be called from the main thread."""
        while True:
            try:
                event = self._queue.get_nowait()
                self._draw(event)
            except queue.Empty:
                break

    def _draw(self, event: IndicatorEvent) -> None:
        if self._chart is None:
            return
        try:
            self._do_draw(event)
        except Exception as e:
            log.warning(f"ChartService: draw error (non-fatal): {e}")

    def _do_draw(self, event: IndicatorEvent) -> None:
        c  = event.candle
        ts = c.ts.strftime("%Y-%m-%d %H:%M:%S")

        # ── Candlestick ───────────────────────────────────────────────────────
        bar = pd.Series({
            "time":  ts,
            "open":  c.open,
            "high":  c.high,
            "low":   c.low,
            "close": c.close,
        })

        if not self._candle_initialized:
            self._chart.set(bar.to_frame().T.reset_index(drop=True))
            self._candle_initialized = True
        else:
            self._chart.update(bar)

        # ── Indicator lines ───────────────────────────────────────────────────
        for name, value in event.values.items():
            if name not in self._lines:
                color    = _indicator_color(name, len(self._lines))
                scale_id = "oscillator" if _is_oscillator(name) else None
                line     = self._chart.create_line(name=name, color=color, width=1, price_scale_id=scale_id)
                self._lines[name] = line
                line.set(pd.DataFrame({"time": [ts], name: [value]}))
                log.info(f"ChartService: created line '{name}'  color={color}  scale={'oscillator' if scale_id else 'main'}")
            else:
                self._lines[name].update(pd.Series({"time": ts, name: value}))

        # ── BUY / SELL markers (direct JS) ───────────────────────────────────
        # The library converts string times to Unix timestamps before sending to
        # JS. setMarkers must use the same Unix int so JS can match candles.
        unix_ts = int(pd.Timestamp(ts).timestamp())

        marker_added = False

        if event.cancel_order_ids:
            self._markers.append({
                "time":     unix_ts,
                "position": "aboveBar",
                "color":    "#9e9e9e",
                "shape":    "circle",
                "text":     f"CANCEL({len(event.cancel_order_ids)})",
                "size":     1,
            })
            marker_added = True

        if event.signal == Signal.BUY:
            self._markers.append({
                "time":     unix_ts,
                "position": "belowBar",
                "color":    "#26a69a",
                "shape":    "arrowUp",
                "text":     f"BUY {event.qty}@{c.close:.2f}",
                "size":     2,
            })
            marker_added = True
        elif event.signal == Signal.SELL:
            self._markers.append({
                "time":     unix_ts,
                "position": "aboveBar",
                "color":    "#ef5350",
                "shape":    "arrowDown",
                "text":     f"SELL {event.qty}@{c.close:.2f}",
                "size":     2,
            })
            marker_added = True

        if marker_added:
            self._set_markers()

    def _set_markers(self) -> None:
        self._chart.run_script(
            f'{self._chart.id}.series.setMarkers({json.dumps(self._markers)})'
        )

    def refresh_stats(self) -> None:
        """Refresh the stats overlay from current tracker state. Call from main thread every ~50ms."""
        if self._chart is None or self._tracker is None:
            return
        net        = self._tracker.net_qty
        pos        = self._tracker.position.value
        pnl        = self._tracker.net_pnl
        count      = self._tracker.trade_count
        pos_text   = pos if net == 0 else f"{pos} {abs(net)}"
        entry_text = f"Entry ₹{self._tracker.entry_price:.2f}" if net != 0 else "Entry —"
        text       = f"{pos_text}      {entry_text}      P&L ₹{pnl:+.2f}      Trades {count}"
        self._chart.run_script(
            f"var d=document.getElementById('chart-stats-overlay');"
            f"if(d)d.innerText='{text}';"
        )

    def stop(self) -> None:
        if self._chart:
            self._chart.exit()
        log.info("ChartService: chart closed.")
