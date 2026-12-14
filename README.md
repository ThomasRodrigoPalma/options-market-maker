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

- [x] **0. Setup:** tools, Git, GitHub
- [x] **1. Data:** collector pulling Deribit BTC option quotes into SQLite every 5 s (passed a 24h run without crashing, ~30M rows)
- [ ] **2. Pricing:** Black-76 pricer, implied vol (Newton with bisection fallback), Greeks, vol smile *(in progress)*
- [ ] **3. Simulator:** replay recorded data, fill model, P&L
- [ ] **4. Strategy + risk:** quoting, delta hedging with the perpetual, risk limits, kill switch
- [ ] **5. Speed:** rewrite the pricer in C++
- [ ] **6. Paper trading** on Deribit testnet
- [ ] **7. Write-up:** results and lessons

## Status

**Phase 2 (Pricing), almost done.**
- Implied vol checked against Deribit's `mark_iv` on a live snapshot: **median difference 0.003 vol points** across 405 OTM options
- Delta, gamma, vega and theta implemented and tested
- First risk report: total Greeks and the delta hedge for a position, on live data
- Next: the vol smile per expiry