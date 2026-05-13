from __future__ import annotations
from dataclasses import dataclass, field

from entities.enums.signal import Signal


@dataclass
class StrategyResult:
    signal:           Signal           = Signal.HOLD
    qty:              int              = 0
    indicators:       dict[str, float] = field(default_factory=dict)
    cancel_order_ids: list[str]        = field(default_factory=list)
