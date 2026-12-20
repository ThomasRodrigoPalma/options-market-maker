# Options Market Maker

## What
A market maker continuously quotes a price to buy (bid) and a price to sell (ask), and earns the small gap between them (the spread) while managing the risk of the positions it ends up holding.
I'm building a simple options market maker on Deribit (BTC options) from scratch, to learn trading, quantitative finance and systems programming by actually doing it.

## Stack
- Python: data collection, pricing, simulation
- SQL (SQLite): storing market data
- C/C++: fast pricing engine
- Git/GitHub: version control

## Roadmap

- [x] **0. Setup** — tools, Git, GitHub
- [x] **1. Data** — collector pulls Deribit BTC option quotes into SQLite every 5 s (24 h test passed, ~30M rows)
- [x] **2. Pricing** — Black-76, implied vol (Newton + bisection), Greeks, vol smile, SVI fit with butterfly-arbitrage check
- [x] **3. Simulator v1** — replay of recorded snapshots, trade-through fill model, mark-to-market P&L split into spread / inventory / fees
- [ ] **4. Strategy and risk** — *in progress*
  - [x] inventory skew (reservation price, Avellaneda–Stoikov style)
  - [x] delta hedge with the BTC perpetual
  - [ ] multi-strike quoting from the SVI curve, portfolio vega management
  - [ ] risk limits and kill switch
- [ ] **1b. Collector v2** — websockets: full order book with sizes, every trade, ms timestamps — *in progress*
  - [x] websocket connection with heartbeat and auto-reconnect (tested with a real Wi-Fi outage)
  - [x] hourly compressed raw files with nanosecond receive timestamps
  - [x] order-book gap detection (change_id chain)
  - [x] health report every minute with a "feed went silent" alarm
  - [x] main collector: all ~1,000 BTC option books + option trades + perp book + index, on two connections
  - [ ] gap repair, daily instrument refresh, 2-week run on a VPS
- [ ] **3b. Simulator v2** — event-driven: queue position, latency, fills from real trades
- [ ] **5. Speed** — pricer rewritten in C++
- [ ] **6. Paper trading** — Deribit testnet
- [ ] **7. Write-up** — results and lessons

## Status

Phases 0–3 done. Implied vol matches Deribit's `mark_iv` (median diff ~0.003 vol pts on 405 OTM options), and an SVI fit sits inside the bid/ask on 60 of 64 strikes.

First backtest (one put, 20 h of data, toy fill model) is honest about results: without inventory control the profit was almost all directional luck. With skew and a delta hedge, spread earned (~$145) was eaten by fees, and the remaining losses came from implied-vol moves (vega), not BTC moves. Next: finish the websocket collector (see below), then multi-strike quoting with portfolio vega.

## Collector v2: real-time websocket recorder (in progress)

Replaces the 5-second REST poller (v1) with a live Deribit websocket feed, so every order book change and every trade is recorded, not just snapshots.

Done so far (`collector/`):
- **ws_conn.py**: websocket connection with heartbeat, batched subscriptions and auto-reconnect with backoff
- **writer.py**: saves every raw message with a nanosecond arrival timestamp into hourly zstd-compressed JSONL files (`data/raw/YYYY-MM-DD/HH.jsonl.zst`)
- **peek.py**: reads a file back to check what was saved (222 written = 222 read in testing)
- **gaps.py**: checks the `change_id` chain of every order book and logs any missing update; tested with a faked gap (caught) and live data (0 gaps)

The websocket collector now records the whole Deribit BTC options market (~40–120 messages/s, 0 gaps in first tests). Next: gap repair and daily instrument refresh, a 2-week run, then multi-strike quoting with portfolio vega.
