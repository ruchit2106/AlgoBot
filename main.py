"""
main.py — entry point
Run: python main.py
"""
from __future__ import annotations
import logging
import sys

from config import Config
from services.login_service import LoginService
from services.order_service import OrderService
from services.paper_order_service import PaperOrderService
from engine.algo_engine import AlgoEngine
from helpers import get_token
from utils.prompts import (
    pick_first_login,
    pick_symbol,
    pick_exchange,
    pick_quantity,
    pick_paper_mode,
    pick_candle_minutes,
    pick_strategy,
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

    # ── 3. Resolve instrument token ───────────────────────────────────────────
    print(f"Looking up token for {symbol} on {exchange}...")
    instrument_token = get_token(kite, symbol, exchange)

    if not instrument_token:
        log.error(f"'{symbol}' not found on {exchange}.")
        log.error(f"Run:  python utils/instrumentation.py {symbol} {exchange}")
        sys.exit(1)

    log.info(f"Instrument token: {instrument_token}")

    # ── 4. Candle width & strategy ────────────────────────────────────────────
    candle_minutes = pick_candle_minutes()
    strategy       = pick_strategy(cfg, quantity)

    # ── 5. Order service ──────────────────────────────────────────────────────
    if pick_paper_mode():
        order_svc = PaperOrderService(symbol, strategy.name, candle_minutes)
        log.info("Running in PAPER mode — no real orders will be placed.")
    else:
        order_svc = OrderService(kite, cfg, symbol, exchange)

    # ── 6. Run ────────────────────────────────────────────────────────────────
    engine = AlgoEngine(kite, cfg, strategy, order_svc, symbol, exchange, instrument_token, candle_minutes, quantity)
    log.info(f"=== {symbol} | qty={quantity} | {cfg.PRODUCT} | ===")
    engine.start()


if __name__ == "__main__":
    main()
