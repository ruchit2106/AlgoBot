"""
run_backtest.py — backtest entry point
Run: python run_backtest.py
"""
from __future__ import annotations
import logging
import sys

from config import Config
from services.login_service import LoginService
from backtest.backtest_engine import BacktestEngine
from helpers import get_token
from utils.prompts import (
    pick_first_login,
    pick_symbol,
    pick_exchange,
    pick_quantity,
    pick_candle_minutes,
    pick_strategy,
    pick_date,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def main() -> None:
    cfg   = Config()
    login = LoginService(cfg)

    # ── 1. Login ──────────────────────────────────────────────────────────────
    if pick_first_login():
        kite = login.first_login()
    else:
        try:
            kite = login.load_token()
        except RuntimeError as e:
            log.error(str(e))
            sys.exit(1)

    # ── 2. Symbol & quantity ──────────────────────────────────────────────────
    symbol   = pick_symbol()
    exchange = pick_exchange()
    quantity = pick_quantity()

    # ── 3. Date range ─────────────────────────────────────────────────────────
    from_date = pick_date("From date")
    to_date   = pick_date("To   date")

    if from_date > to_date:
        log.error("from_date cannot be after to_date.")
        sys.exit(1)

    # ── 4. Resolve instrument token ───────────────────────────────────────────
    print(f"Looking up token for {symbol} on {exchange}...")
    instrument_token = get_token(kite, symbol, exchange)

    if not instrument_token:
        log.error(f"'{symbol}' not found on {exchange}.")
        sys.exit(1)

    log.info(f"Instrument token: {instrument_token}")

    # ── 5. Candle width & strategy ────────────────────────────────────────────
    candle_minutes = pick_candle_minutes()
    strategy       = pick_strategy(cfg, quantity)

    # ── 6. Run ────────────────────────────────────────────────────────────────
    engine = BacktestEngine(kite, cfg, strategy, instrument_token, symbol, quantity, candle_minutes)
    log.info(f"=== BACKTEST  {symbol}  {candle_minutes}min candles ===")
    engine.run(from_date, to_date)


if __name__ == "__main__":
    main()
