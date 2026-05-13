from __future__ import annotations
from dataclasses import dataclass, field

from entities.candle import Candle
from entities.enums.signal import Signal


@dataclass
class CandleEvent:
    candle: Candle


@dataclass
class IndicatorEvent:
    candle:           Candle
    values:           dict[str, float]
    signal:           Signal
    qty:              int
    cancel_order_ids: list[str] = field(default_factory=list)
