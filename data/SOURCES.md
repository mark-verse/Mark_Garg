# Data sources

## NSE F&O UDiFF bhavcopy (official, EOD)
- URL pattern: https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_YYYYMMDD_F_0000.csv.zip
- Fetched by `python -m src.data.fetch_history START END [HHMM]`; kept rows: NIFTY & BANKNIFTY index options (IDO) and futures (IDF), saved to data/raw/fo_idx/YYYYMMDD.csv (gitignored). Every attempt logged in data/raw/fo_idx/fetch_log.csv (fails = holidays/404s, not hidden).
- Fields: OHLC, close, settle, underlying price, OI, OI change, volume, lot size (NewBrdLotQty), actual expiry date.
- LIMITATIONS: end-of-day only. No intraday bars, no bid/ask. Does NOT satisfy PROMPT.md §7 minute-level requirement. Usable only for EOD research (e.g. positional/expiry-to-expiry structures) with modelled slippage; intraday strategies: INSUFFICIENT DATA.
- Range requested: 2024-11-21 → 2026-12-15 (post SEBI Nov-2024 curbs).

## Not available
- Minute-level index/futures/options with bid/ask: no source yet. NEEDS HUMAN DECISION (broker historical API or paid vendor).
