# AlgoBot — Project State

## Folder Structure

```
AlgoBot/
├── main.py                        ← entry point, run this
├── tokens.json                    ← access token lives here (not in .env)
├── .env                           ← only API_KEY and API_SECRET
├── config/
│   └── config.py                  ← Config class: API_KEY, API_SECRET, SMA_PERIOD, PRODUCT, MAX_DAILY_LOSS
├── entities/
│   └── signal.py                  ← Signal enum: BUY, SELL, HOLD
├── strategies/
│   ├── base.py                    ← Strategy ABC: on_tick(ltp) -> Signal, reset()
│   └── sma_crossover.py           ← SMACrossover(period): single SMA, price vs SMA
├── services/
│   ├── login_service.py           ← LoginService(cfg): first_login(), load_token()
│   └── order_service.py           ← OrderService(kite, cfg, symbol, qty, exchange): place_buy(), place_sell()
├── engine/
│   └── algo_engine.py             ← AlgoEngine(kite, cfg, strategy, order_svc, symbol, exchange, token)
├── helpers/
│   └── instrument_helper.py       ← get_token(kite, symbol, exchange) -> int | None
└── utils/                         ← standalone scripts, zero project dependencies
    ├── testing.py                 ← reads tokens.json, checks kite.profile()
    └── instrumentation.py         ← reads tokens.json, searches instrument tokens by symbol
```

## Key Design Decisions

- **No candles, no polling** — pure KiteTicker WebSocket on_ticks stream
- **Strategy is plug and play** — implement Strategy ABC (on_tick), swap one line in main.py
- **Config flows from main** — Config() created once in main.py, passed as parameter everywhere. No file imports Config directly except main.py
- **Token storage** — tokens.json at project root. .env only has API_KEY and API_SECRET
- **Utils are fully standalone** — zero imports from main project code
- **Helpers folder** — get_token() lives here, used by main.py

## Login Flow (main.py console)

1. "First login? (y/n)" → y = browser flow, n = load tokens.json
2. "Symbol (e.g. IDEA):"
3. "Exchange [NSE]:"
4. "Quantity:"
5. Instrument token auto-resolved via helpers/instrument_helper.py
6. KiteTicker connects, blocks on engine.start()

## Current Strategy

SMACrossover(period=10) — single SMA on raw tick LTP. LTP > SMA = BUY, LTP < SMA = SELL.

## Not Yet Done

- Threading (Queue between KiteTickerThread and StrategyThread) — discussed, not needed yet for single-stock SMA
- Only MIS intraday market orders currently
