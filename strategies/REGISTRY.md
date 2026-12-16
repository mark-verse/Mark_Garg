# Strategy registry

| id | strategy | status | data basis | OOS trades | PF | expectancy | maxDD | notes |
|---|---|---|---|---|---|---|---|---|
| S1 | NIFTY weekly bull-put credit spread, expiry-to-expiry, EOD entry (src/backtest/eod_spread.py) | RESEARCH | NSE EOD bhavcopy only | 0 | – | – | – | Engine built 2026-12-16; no validated trials. Cannot pass §7 gates on EOD data alone (no bid/ask, no intraday stops). |
