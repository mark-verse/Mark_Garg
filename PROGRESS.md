# PROGRESS
Status (EOD 2026-12-09): net PnL ₹0 · cumulative ₹0 · drawdown 0% · open RCAs 0 · first task tomorrow: pre-market checklist, then build src/data instrument-master + costs modules with tests.

| iter | IST | phase | OOS PF | expectancy | maxDD | net PnL | open RCAs |
|---|---|---|---|---|---|---|---|
| 1 | 19:22 | shutdown-window scaffold | n/a | n/a | n/a | 0 | 0 |
| 2 | 2026-12-16 19:01 | review: data + backtest engine | n/a (no trials) | n/a | n/a | 0 | 0 |

## Iteration 1
Repo was empty; created layout and placeholder files. No code, no tests (pytest not run — none exist), no backtests, no data.

## Iteration 2 (2026-12-16, review phase)
- Data: NSE official F&O EOD bhavcopy (UDiFF) now reachable (new env with nsearchives.nseindia.com allowed). `src/data/bhavcopy.py`, `src/data/fetch_history.py`; NIFTY/BANKNIFTY index rows from 2024-11-21 downloading to data/raw/fo_idx (gitignored). EOD only: no intraday, no bid/ask — see data/SOURCES.md.
- Code: cost model (`src/backtest/costs.py`, rates in config/costs.yaml are UNVERIFIED), metrics, risk limits (§6), EOD bull-put spread backtester + CLI.
- Tests: 14 passed (`pytest -q`).
- No tuning, no backtest trials run yet. Metrics before → after: none → none.
- Next: run S1 in-sample trials only (log each in TRIALS.md), then ±20% sensitivity, 2× costs, Monte Carlo; OOS once, at the end.

## NEEDS HUMAN DECISION
- Verify config/costs.yaml against your broker's charges page.
- Minute-level data with bid/ask (needed for §7 intraday standard and SL simulation).
- Broker choice, capital, static-IP/session setup, data source for minute/option-chain history.
