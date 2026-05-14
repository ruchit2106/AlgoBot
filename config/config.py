from __future__ import annotations
import os
from datetime import datetime, time as time_of_day
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Kite credentials
    API_KEY:    str = os.getenv("KITE_API_KEY",    "")
    API_SECRET: str = os.getenv("KITE_API_SECRET", "")

    # Order
    PRODUCT: str = "MIS"

    # Squareoff: close all positions at or after this time (candle end_ts)
    SQUAREOFF_TIME:   time_of_day = time_of_day(15, 14)
    # Market hours: ignore ticks outside this window (pre-market, post-market, weekends, holidays)
    MARKET_OPEN_TIME:  time_of_day = time_of_day(9, 15)
    MARKET_CLOSE_TIME: time_of_day = time_of_day(15, 30)

    # Backtest replay speed: seconds to wait between each candle (0 = instant)
    REPLAY_SPEED_S: float = 0.1

    # Session logs
    LOG_DIR: str = "session_logs"

    @staticmethod
    def session_log_path(mode: str) -> str:
        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return os.path.join(Config.LOG_DIR, f"{mode}_{ts}.jsonl")
