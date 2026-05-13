"""
utils/testing.py — connection check
Reads access token from tokens.json and verifies the Kite session.

Run:
    python utils/testing.py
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

kite = KiteConnect(api_key=os.getenv("KITE_API_KEY"))
kite.set_access_token(access_token)

try:
    profile = kite.profile()
    print(f"User    : {profile['user_name']}  ({profile['email']})")
    print(f"Broker  : {profile['broker']}")
    print(f"Token   : {access_token[:10]}...")
    print("\nConnection OK.")
except Exception as e:
    print(f"Connection FAILED: {e}")
    sys.exit(1)
