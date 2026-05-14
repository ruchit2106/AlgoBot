from __future__ import annotations
from datetime import datetime

from strategies.registry import STRATEGIES

_VALID_MINUTES = {1, 3, 5, 15, 30}


def pick_first_login() -> bool:
    return input("First login? (y/n): ").strip().lower() == "y"


def pick_symbol() -> str:
    return input("Symbol (e.g. IDEA): ").strip().upper()


def pick_exchange() -> str:
    val = input("Exchange [NSE]: ").strip().upper()
    return val or "NSE"


def pick_quantity() -> int:
    while True:
        raw = input("Quantity (min 1): ").strip()
        try:
            qty = int(raw)
            if qty >= 1:
                return qty
        except ValueError:
            pass
        print("  Enter an integer of 1 or more.")


def pick_paper_mode() -> bool:
    return input("Paper mode? (y/n): ").strip().lower() == "y"


def pick_candle_minutes() -> int:
    opts = "/".join(str(m) for m in sorted(_VALID_MINUTES))
    while True:
        raw = input(f"Candle width in minutes [{opts}]: ").strip()
        try:
            mins = int(raw)
            if mins in _VALID_MINUTES:
                return mins
        except ValueError:
            pass
        print(f"  Enter one of: {opts}")


def pick_date(label: str) -> datetime:
    while True:
        raw = input(f"{label} (YYYY-MM-DD): ").strip()
        try:
            return datetime.strptime(raw, "%Y-%m-%d")
        except ValueError:
            print("  Invalid format. Use YYYY-MM-DD (e.g. 2024-01-01)")


def pick_strategy(cfg, qty: int):
    keys = ", ".join(STRATEGIES)
    while True:
        key = input(f"Strategy [{keys}]: ").strip().lower()
        if key in STRATEGIES:
            return STRATEGIES[key](cfg, qty)
        print(f"  Unknown strategy '{key}'. Choose from: {keys}")
