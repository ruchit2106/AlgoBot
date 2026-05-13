from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Candle:
    open:   float
    high:   float
    low:    float
    close:  float
    ts:     datetime   # bucket start
    end_ts: datetime   # bucket end (= next bucket start)
