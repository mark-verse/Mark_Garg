# PROGRESS
Status (EOD 2026-12-16): today net PnL ₹0 (no trades) · cumulative ₹0 · drawdown 0% · open RCAs 0 · first task tomorrow: verify config/costs.yaml, check the 29 failed bhavcopy dates in fetch_log.csv are all holidays (download finished: 510 days ok, 2024-11-21→2026-12-15), then design S1 width sensitivity on 50/150 and a bid/ask-aware fill model. Iteration-2 commit is local only (push 403); today's later edits are uncommitted per human instruction.

| iter | IST | phase | OOS PF | expectancy | maxDD | net PnL | open RCAs |
|---|---|---|---|---|---|---|---|
| 1 | 19:22 | shutdown-window scaffold | n/a | n/a | n/a | 0 | 0 |
| 2 | 2026-12-16 19:08 | review: data + backtest engine + S1 trial 1 (IS only) | OOS n/a; IS PF 3.00 (58 tr) | IS ₹121/tr | IS 0.49% | 0 | 0 |

## Iteration 1
Repo was empty; created layout and placeholder files. No code, no tests (pytest not run — none exist), no backtests, no data.

## Iteration 2 (2026-12-16, review phase)
- Data: NSE official F&O EOD bhavcopy (UDiFF) now reachable (new env with nsearchives.nseindia.com allowed). `src/data/bhavcopy.py`, `src/data/fetch_history.py`; NIFTY/BANKNIFTY index rows from 2024-11-21 downloading to data/raw/fo_idx (gitignored). EOD only: no intraday, no bid/ask — see data/SOURCES.md.
- Code: cost model (`src/backtest/costs.py`, rates in config/costs.yaml are UNVERIFIED), metrics, risk limits (§6), EOD bull-put spread backtester + CLI.
- Tests: 14 passed (`pytest -q`).
- Trial 1 (in-sample only, one parameter set chosen before running, no tuning): 58 trades, net +₹7,024, PF 3.00, maxDD ₹2,445; but average win ₹192 vs average loss ₹1,172 and ~0.01–0.08R per winner — tail-risk profile. Not promotable (<100 trades, EOD-only fills). OOS untouched.
- Robustness trials 2–7 (IS): otm −20% → PF 0.77, net −₹5,023 (FAIL); otm +20% → PF 2.34; 2× costs → PF 2.05 (pass); 10% slippage → PF 0.93 (FAIL); width 80/120 → no trades (NIFTY strikes are 50 apart). S1 fails robustness and stays RESEARCH.
- NOT COMMITTED: human asked to leave the commit; iteration-2 commit (code) exists locally but push failed with GitHub 403 after environment switch.
- Next: verify costs, get bid/ask or intraday data to model real fills; consider other structures. Previously planned: run S1 in-sample trials only (log each in TRIALS.md), then ±20% sensitivity, 2× costs, Monte Carlo; OOS once, at the end.

## NEEDS HUMAN DECISION
- Verify config/costs.yaml against your broker's charges page.
- Minute-level data with bid/ask (needed for §7 intraday standard and SL simulation).
- Broker choice, capital, static-IP/session setup, data source for minute/option-chain history.

## 2026-12-18 20:0x IST — one-off after-hours check (human overrode the 19:29 stop)
- Fetched NSE EOD bhavcopy 16–18 Dec (ok, ~3.2k index rows/day).
- S1 base rules (otm 2%, width 100, slip 5%), forward-tracking only, NOT a backtest result, NOT counted as a trial, no order placed:
  - Entry 16-Dec close: NIFTY 25666.70; short 25150 PE @24.55, long 25050 PE @16.20, expiry 22-Dec, lot 65. Credit after slippage ₹6.31/unit; max loss ₹6,090; entry charges ₹50.59.
  - 17-Dec: NIFTY 25660.25; unrealised net if closed −₹106.
  - 18-Dec: NIFTY 25728.55; unrealised net if closed +₹225 (gross +₹324).
- Final result only after the 22-Dec expiry. Uncommitted, per human instruction.
