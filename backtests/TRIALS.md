# Trials log (every variant tried counts toward overfitting)

Split plan for S1 (fixed BEFORE any run): in-sample 2024-11-21 → 2025-12-31; out-of-sample 2026-01-01 → 2026-12-15. OOS is not to be looked at during tuning.

| # | date | strategy | params | period | trades | net ₹ | PF | maxDD | notes |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-16 | S1 | otm=2%, width=100, slip=5% of premium, 1 lot, costs 1× (unverified rates), notional capital ₹5L (assumption) | IS 2024-11-21→2025-12-31 | 58 | +7,024 | 3.00 | ₹2,445 (0.49%) | win 94.8%; avg win ₹192 vs avg loss ₹1,172; credits only ₹0.2–8/unit against ₹100 width → risk ~₹2.3k–7.5k per trade to make ₹25–200 (≈0.01–0.08R). Worst trade −1.0R (2024-12-19). Top-5 = 35% of profit. 58 < 100 trades. EOD close fills on deep-OTM options are likely optimistic (5% slip may be < real spread at ₹1 premiums). Tail-risk profile §7 warns about. Not promotable. OOS not touched. Results: backtests/results/eod_spread_20261216_133748.csv |
| 2 | 2026-12-16 | S1 sens. | otm=1.6% (−20%) | IS | 59 | −5,023 | 0.77 | ₹16,042 | FAILS ±20% sensitivity. avg loss ₹4,295. eod_spread_20261216_133816.csv |
| 3 | 2026-12-16 | S1 sens. | otm=2.4% (+20%) | IS | 59 | +3,611 | 2.34 | ₹2,476 | eod_spread_20261216_133822.csv |
| 4 | 2026-12-16 | S1 sens. | width=80 | IS | 0 | – | – | – | INSUFFICIENT: NIFTY strikes are 50 apart, no 80-pt wing exists. Sensitivity on width must use 50/150. |
| 5 | 2026-12-16 | S1 sens. | width=120 | IS | 0 | – | – | – | Same as #4. |
| 6 | 2026-12-16 | S1 stress | 2× costs | IS | 58 | +4,066 | 2.05 | ₹2,501 | survives 2× costs. eod_spread_20261216_133838.csv |
| 7 | 2026-12-16 | S1 stress | slip=10% of premium | IS | 50 | −273 | 0.93 | ₹2,796 | FAILS: edge disappears with 10% slippage (8 entries skipped, no credit). eod_spread_20261216_133844.csv |

**Verdict after 7 trials (2026-12-16):** S1 at otm=2%/width=100 is NOT robust in-sample (loses at otm −20% and at 10% slippage). Stays RESEARCH. OOS still untouched. No tuning to "fix" it: picking otm=2.4% after seeing #3 would be curve-fitting on 7 trials.

## PRE-REGISTRATION 2026-12-18 (written BEFORE running any variant below; see rca/RCA-20261218-01.md)
Hypothesis (from in-sample RCA only): S1's loss is structural. Baseline has no exit rule (violates PROMPT §6) and enters regardless of whether the credit pays for the risk (44 of 58 IS trades had credit < historical expected loss). Two rule changes, each motivated by the RCA, fixed in advance:
- F1 "stop": exit at close of any day the underlying closes <= short strike (buy back at that day's close marks, 5% slippage).
- F2 "edge filter": enter only if credit_after_slippage >= theta × Black-76 fair value of the spread at trailing realised vol (lookback L trading days, closes before entry day only). Primary: theta=1.0, L=20. Sensitivity (IS only): theta ∈ {0.8, 1.2}, L ∈ {15, 30}.
Variants: V0 baseline; V0e like-for-like baseline (theta=0, i.e. only entries with vol history); V1 = F1; V2 = F2; V3 = F1+F2.
Selection rule (fixed now): choose among V1/V2/V3 on IN-SAMPLE only; prefer the simplest variant that (a) does not lose more than 10% of V0e's IS net PnL from trades it removes or changes while winning, (b) improves profit factor and max drawdown, (c) passes ±20% otm, 10% slippage, 2× cost stress on IS with PF > 1. If none qualifies → conclude NO FIX VALIDATED. OOS (entries 2026-01-01 → expiries ≤ 2026-12-18) is run ONCE for V0 and the chosen variant after selection; no changes after seeing it.
Boundary: IS = entry and expiry ≤ 2025-12-31 (the 2025-12-31 entry, expiring 2026-01-06, belongs to neither set).
Incidental disclosure: while computing realised-vol regimes I printed 2026 annualised close-to-close vol (≈15%) — descriptive only, no trade outcomes; not used in design.

## ROUND 2 pre-registration (2026-12-18, after seeing round-1 IS results below; logged as additional trials)
Round-1 IS results (python -m src.analytics.compare --window is --stress --sens): V1 stop PF 0.97/net −341 (harmful); V2 edge filter removes both removable losers but also 31 winners (−₹5,824, −64% of V0e profit) → fails selection criterion (a). Per the fixed rule: NO round-1 variant validated.
New hypothesis motivated by the RCA sizing finding (max loss of 1 lot at lot=75, width 100 ≈ ₹7.4k = 1.5% of the assumed ₹5L capital > 1% rule in PROMPT §6): V4 = baseline with width 50 (max loss ≈ ₹3.7k < 1%). This is a risk-rule compliance change, not an alpha filter. Evaluated on IS first; OOS once with all declared variants.

## RESULTS (all numbers copied from backtests/results/compare_is_20261218.txt and compare_oos_20261218.txt; reproduce: `python -m src.analytics.compare --window is --stress --sens` / `--window oos`)
Settings for all rows unless stated: otm 2%, width 100, slip 5% of premium, 1 lot, costs 1× (UNVERIFIED rates), notional capital ₹5L (assumption, not set by human).
IS (entries 2024-11-21→2025-12-31, expiry ≤ 2025-12-31):
| variant | trades | net ₹ | PF | win | avg loss ₹ | maxDD ₹ |
|---|---|---|---|---|---|---|
| V0 baseline | 58 | +7,024 | 3.00 | 95% | −1,172 | 2,445 |
| V0e like-for-like (needs 20d vol history) | 54 | +9,160 | 9.55 | 96% | −535 | 1,038 |
| V1 stop | 58 | −341 | 0.97 | 93% | −2,685 | 7,478 |
| V2 edge θ=1.0 L=20 | 21 | +3,336 | inf | 100% | 0 | 0 |
| V3 edge+stop | 21 | +3,336 | inf | 100% | 0 | 0 |
| V4 width 50 | 51 | −1,737 | 0.42 | 49% | −116 | 2,250 |
V2 sensitivity (IS): θ=0.8 26 tr +4,333; θ=1.2 18 tr +2,453; L=15 23 tr +3,957; L=30 18 tr +2,092 (all 100% win).
Stress (IS): V0e otm 1.6% −3,088 PF 0.84; V0e otm 2.4% +5,889; V0e slip 10% +2,171; V0e 2× costs +6,406; V2 otm 1.6% +3,833 (16 tr); V2 otm 2.4% +2,288; V2 slip 10% +646 (11 tr); V2 2× costs +2,282.
V2 vs V0e per trade (IS): 21 kept unchanged (+3,336), 33 removed (net +5,824: 31 winners, 2 losers [2025-02-07 −1,038; 2025-12-24 −33]). The −2,445 loser (2024-12-13) is inside the 20-day vol warm-up so the filter could not be tested on it.
OOS (entries 2026-01-01→, expiry ≤ 2026-12-18; run ONCE; 49 baseline trades, lot 65; the 2026-12-16 entry is unsettled and excluded):
| variant | trades | net ₹ | exp ₹/tr | PF | win | avg loss ₹ | maxDD ₹ |
|---|---|---|---|---|---|---|---|
| V0 baseline | 49 | −16,569 | −338 | 0.45 | 88% | −5,040 | 22,143 |
| V1 stop | 49 | −24,025 | −490 | 0.35 | 84% | −4,626 | 29,599 |
| V2 edge θ=1.0 | 10 | −3,893 | −389 | 0.39 | 90% | −6,422 | 6,422 |
| V3 edge+stop | 10 | −2,813 | −281 | 0.47 | 90% | −5,341 | 5,341 |
| V4 width 50 | 43 | −7,544 | −175 | 0.24 | 77% | −991 | 8,659 |
V2 vs V0 per trade (OOS): 10 kept (−3,893); 39 removed (net −12,676): 34 winners, 5 losers (2026-02-25 −5,276; 03-18 −6,189; 03-25 −6,113; 05-06 −6,219; 01-07 −22). Remaining loser 2026-09-23 −6,422.
**Selection outcome (per the pre-registered rule): NO FIX VALIDATED.** S1 fails OOS (PF 0.45, 6 losers of 49, five ≈ full max loss on 2.4–4.2% falls in 4 trading days); no variant has positive OOS expectancy; V2 cuts total loss only by trading ~5× less (per-trade expectancy −389 vs −338, i.e. not better).
Trials counted so far for S1: 7 earlier + variants V0e,V1,V2,V3,V4 (5) + 4 V2 sensitivities + 8 V0e/V2 stress runs = 24 distinct configs (V0 = earlier trial 1).
