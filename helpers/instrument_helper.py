from __future__ import annotations
from kiteconnect import KiteConnect


def get_token(kite: KiteConnect, symbol: str, exchange: str = "NSE") -> int | None:
    """Return the instrument_token for an exact symbol match, or None."""
    instruments = kite.instruments(exchange)
    for i in instruments:
        if i["tradingsymbol"] == symbol.upper():
            return i["instrument_token"]
    return None
