from __future__ import annotations
import json
import logging
import webbrowser
from pathlib import Path

from kiteconnect import KiteConnect

log = logging.getLogger(__name__)

_TOKEN_FILE = Path(__file__).parent.parent / "tokens.json"


class LoginService:
    def __init__(self, cfg):
        self._cfg  = cfg
        self._kite = KiteConnect(api_key=cfg.API_KEY)

    def first_login(self) -> KiteConnect:
        url = self._kite.login_url()
        log.info("Opening browser for login...")
        webbrowser.open(url)

        request_token = input(
            "After login, paste the request_token from the redirect URL\n"
            "(URL looks like: 127.0.0.1/?request_token=XXXXX&status=success)\n"
            "request_token: "
        ).strip()

        session      = self._kite.generate_session(request_token, api_secret=self._cfg.API_SECRET)
        access_token = session["access_token"]

        self._kite.set_access_token(access_token)
        self._save(access_token)
        log.info("Login successful. Token saved.")
        return self._kite

    def load_token(self) -> KiteConnect:
        token = self._load()
        if not token:
            raise RuntimeError("No saved token found in tokens.json. Run with first login.")
        self._kite.set_access_token(token)
        log.info("Access token loaded from tokens.json.")
        return self._kite

    def _save(self, token: str) -> None:
        _TOKEN_FILE.write_text(json.dumps({"access_token": token}, indent=2))

    def _load(self) -> str | None:
        if _TOKEN_FILE.exists():
            try:
                return json.loads(_TOKEN_FILE.read_text()).get("access_token")
            except Exception:
                pass
        return None
