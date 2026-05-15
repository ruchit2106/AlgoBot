from __future__ import annotations
from strategies.sma_crossover          import SMACrossover
from strategies.adx_di_crossover       import ADXDICrossover
from strategies.modified_sma_crossover import ModifiedSMACrossover
from strategies.atr_trailing_stop      import ATRTrailingStop
from strategies.dumbo                  import Dumbo

# Key → callable that takes cfg and qty, returns a Strategy instance.
STRATEGIES: dict[str, callable] = {
    "sma5":    lambda cfg, qty: SMACrossover(period=5,  qty=qty),
    "sma10":   lambda cfg, qty: SMACrossover(period=10, qty=qty),
    "sma20":   lambda cfg, qty: SMACrossover(period=20, qty=qty),
    "adx14-7":   lambda cfg, qty: ADXDICrossover(period=14, smoothing_period=7, qty=qty),
    "adx7-7":    lambda cfg, qty: ADXDICrossover(period=7,  smoothing_period=7,  qty=qty),
    "msma":    lambda cfg, qty: ModifiedSMACrossover(fast_period=5, slow_period=11, qty=qty),
    "atr26-1":  lambda cfg, qty: ATRTrailingStop(period=26, multiplier=1.0, qty=qty),
    "dumbo":   lambda cfg, qty: Dumbo(qty=qty),
}
