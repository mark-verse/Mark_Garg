# Data sources

## NSE F&O UDiFF bhavcopy (official, EOD)
- URL pattern: https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_YYYYMMDD_F_0000.csv.zip
- Fetched by `python -m src.data.fetch_history START END [HHMM]`; kept rows: NIFTY & BANKNIFTY index options (IDO) and futures (IDF), saved to data/raw/fo_idx/YYYYMMDD.csv (gitignored). Every attempt logged in data/raw/fo_idx/fetch_log.csv (fails = holidays/404s, not hidden).
- Fields: OHLC, close, settle, underlying price, OI, OI change, volume, lot size (NewBrdLotQty), actual expiry date.
- LIMITATIONS: end-of-day only. No intraday bars, no bid/ask. Does NOT satisfy PROMPT.md §7 minute-level requirement. Usable only for EOD research (e.g. positional/expiry-to-expiry structures) with modelled slippage; intraday strategies: INSUFFICIENT DATA.
- Range requested: 2024-11-21 → 2026-12-15 (post SEBI Nov-2024 curbs).

## Exchange-traded funds (official, EOD)
- `python -m src.data.etf_prices` reads NIFTYBEES, GOLDBEES, JUNIORBEES, SILVERBEES, the momentum funds and the liquid funds from the daily NSE bulletins (data/raw/nse_pr/pd) into data/raw/etf_daily.csv (gitignored, 2010-01-04 on). Prices as traded; splits and the NIFTYBEES dividends of 2012-2015 are applied in `src/research/run_s23.py`, each checked against the price step.

## Not available
- Minute-level index/futures/options with bid/ask: no source yet. NEEDS HUMAN DECISION (broker historical API or paid vendor).
