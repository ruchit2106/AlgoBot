"""
standaloneutilities/order_checker.py — manual BUY/SELL order tester
Places a single real order to verify order flow for a given product type.

Edit the CONFIG section below before running.

Run:
    python standaloneutilities/order_checker.py
"""
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from kiteconnect import KiteConnect

# ── CONFIG — edit before running ─────────────────────────────────────────────
SYMBOL       = "IDEA"
EXCHANGE     = "NSE"
PRODUCT      = "MIS"        # CNC / NRML / MIS
ORDER_TYPE   = "MARKET"      # LIMIT / MARKET
QUANTITY     = 1
PRICE        = 11.76          # ignored if ORDER_TYPE = MARKET
# ─────────────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")

TOKEN_FILE = ROOT / "tokens.json"

if not TOKEN_FILE.exists():
    print("tokens.json not found. Run main.py with first login.")
    sys.exit(1)

access_token = json.loads(TOKEN_FILE.read_text()).get("access_token")
if not access_token:
    print("No access_token in tokens.json.")
    sys.exit(1)

kite = KiteConnect(api_key=os.getenv("KITE_API_KEY"))
kite.set_access_token(access_token)

def place(transaction_type: str) -> None:
    try:
        order_id = kite.place_order(
            variety          = kite.VARIETY_REGULAR,
            exchange         = EXCHANGE,
            tradingsymbol    = SYMBOL,
            transaction_type = transaction_type,
            quantity         = QUANTITY,
            order_type       = ORDER_TYPE,
            product          = PRODUCT,
            price            = PRICE if ORDER_TYPE == "LIMIT" else None,
        )
        print(f"{transaction_type} order placed — order_id={order_id}")
    except Exception as e:
        print(f"{transaction_type} FAILED: {e}")


print(f"\nSymbol={SYMBOL}  Exchange={EXCHANGE}  Product={PRODUCT}  Qty={QUANTITY}  Price={PRICE}  Type={ORDER_TYPE}")
print("-" * 60)

action = input("Action [buy / sell / both]: ").strip().lower()

if action == "buy":
    place(kite.TRANSACTION_TYPE_BUY)
elif action == "sell":
    place(kite.TRANSACTION_TYPE_SELL)
elif action == "both":
    place(kite.TRANSACTION_TYPE_BUY)
    place(kite.TRANSACTION_TYPE_SELL)
else:
    print("Unknown action. Use: buy / sell / both")
