# Research prompt: find an intraday edge on the 20 finished NIFTY 100 stocks (paper mode only)

You are an independent quant reviewer. Context: ₹50,000 capital, 1% risk (₹500) per trade, NSE cash equities, 1-minute bars (2021-01-01..2026-12-18) for 20 stocks (data/ref/s8_universe_20.txt), costs on every trade (config/costs.yaml, UNVERIFIED), PAPER mode only, no tuning on TEST, every trial logged (backtests/TRIALS.md).

## What the outside evidence says (read this first; all links found 2026-12-22, none independently verified by us)
- SEBI, July 2024: 71% of individual intraday cash-equity traders lost money in FY23; loss-makers paid costs equal to 57% of their losses. https://www.sebi.gov.in/sebi_data/attachdocs/jul-2024/1721818140715.pdf
- DataPointX, NIFTY 50 stocks 2016-2026, round trip about 6.5 bps: ORB guide 0/8 variants profitable; Supertrend, Open=Low/High (gross 5.2 bps), Camarilla, noise-band and late-day momentum all lose after costs; across 32 setups 24 made money before costs and 0 after. https://datapointx.com/research/in/costs-are-the-strategy
- LeadFinn / TradingWatch, 15 NIFTY 50 stocks, one year: VWAP cross, EMA crossover, previous-day high/low breakout, NR7, inside bar, Bollinger, RSI all lose after charges.
- A public repo (abhishinde24/intraday-research) rejects ORB, gap fade (PF 0.93), VWAP reversion, RSI(2), overnight drift; its other document claims gap fade PF 1.35 over 12 years. The two claims CONFLICT, so neither is trusted.
- A public daily-bar mean-reversion repo (CuriousObservator) claims PF 1.31 at 20 bps costs; daily bars, not independently checked.
- Our own result: S8 (ORB) on these 20 stocks lost money after costs on TRAIN (all 5 cutoffs) and TEST (net -12,089, PF 0.55, 0/5 gates).

## Hard rules for any proposal
1. Rules fixed before looking at results; every variant logged; no peeking at TEST (2025-01-01..2026-12-18). TEST is used once for one finalist.
2. At ₹50,000 the flat brokerage is a large share of a small ticket; test a finalist also with lower brokerage as a REPORT-ONLY sensitivity.
3. Prefer ideas with a mechanism and low turnover (fewer, larger moves per trade), not indicator combinations.
4. A candidate must beat a random-entry control and survive 2x costs. A pass is only a candidate; it still needs >=20 forward paper trades.

## Task
Critique the candidates S9 (gap fade) and S10 (open = low/high) pre-registered in backtests/TRIALS.md, say what could be wrong with the test design (look-ahead, survivorship, costs, unadjusted prices), and propose at most 2 additional, mechanistically different candidates with exact rules. Do not claim any profit that has not been computed from data.
