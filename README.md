# AlgoBot

Candle-based algorithmic trading bot for Zerodha via the KiteConnect API.
Signals are evaluated when each candle closes. Supports live trading, backtesting
on historical data, and replay of past sessions.

## Python Version

**Requires Python 3.12. Will not work on Python 3.13 or 3.14.**

`lightweight-charts` (the charting library) depends on `pythonnet` on Windows, which does not yet support Python 3.13+. Install Python 3.12 before proceeding.

## Setup

```bash
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```
KITE_API_KEY=your_api_key
KITE_API_SECRET=your_api_secret
```

## Usage

```bash
python main.py                  # Live trading (CLI prompts)
python run_backtest.py          # Backtest on historical data (CLI prompts)
python replay.py <session_log>  # Replay a recorded session log
```

Session logs are written to `session_logs/` as JSONL — one meta line, then one
line per candle with OHLC, signal, quantity and indicator values.

## Requirements

- Python 3.12
- Zerodha KiteConnect account with API access
- `.env` file with `KITE_API_KEY` and `KITE_API_SECRET`

## Strategies

Strategies are preconfigured — pick a key at launch.

| Key | Strategy | Parameters |
|---|---|---|
| `sma5` | SMA Crossover | period 5 |
| `sma10` | SMA Crossover | period 10 |
| `sma20` | SMA Crossover | period 20 |
| `msma` | Modified SMA Crossover | fast period, slow period |
| `adx14-7` | ADX/DI Crossover | ADX 14, smoothing 7 |
| `adx7-7` | ADX/DI Crossover | ADX 7, smoothing 7 |
| `adx84-42` | ADX/DI Crossover | ADX 84, smoothing 42 |
| `atr26-1` | ATR Trailing Stop | ATR 26, multiplier 1 |
| `dumbo` | Random (testing only) | — |

Candle widths: 10 seconds, or 1, 3, 5, 15 or 30 minutes.

## Notes

- Product type is `MIS` — intraday margin, which is what allows short selling on equity.
- Positions are squared off automatically at 15:15.
- No weekend or holiday calendar. Ticks outside 09:15–15:30 are dropped.
