"""
utils/instrumentation.py — instrument token lookup
Reads access token from tokens.json and searches Zerodha's instrument master.
"""
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from kiteconnect import KiteConnect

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

query    = input("Symbol: ").strip().upper()
exchange = input("Exchange [NSE]: ").strip().upper() or "NSE"

kite = KiteConnect(api_key=os.getenv("KITE_API_KEY"))
kite.set_access_token(access_token)

try:
    print(f"Fetching instruments for {exchange}...")
    instruments = kite.instruments(exchange)
except Exception as e:
    print(f"Failed: {e}")
    sys.exit(1)

results = [i for i in instruments if query in i["tradingsymbol"]]

if not results:
    print(f"No matches for '{query}' on {exchange}.")
    sys.exit(0)

row = "{:<20} {:<14} {:<40} {}"
print()
print(row.format("Symbol", "Token", "Name", "Type"))
print("-" * 85)
for i in results:
    print(row.format(
        i["tradingsymbol"],
        i["instrument_token"],
        (i["name"] or "")[:38],
        i["instrument_type"],
    ))
print(f"\n{len(results)} result(s).")
