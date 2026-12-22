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

## S2 PRE-REGISTRATION 2026-12-18 ~20:25 IST (human request: not NIFTY-only; pick the best underlying each day). Written BEFORE any S2 backtest was run.
Strategy S2 = cross-sectional EOD defined-risk credit spread over ALL NSE F&O underlyings (stock + index options from the official bhavcopy; src/backtest/multi_spread.py).
Daily: for every underlying with options expiring 10–40 calendar days ahead, build a put spread (short ≈1.0σ, long ≈1.5σ below spot, σ = trailing 20-day realised vol, scaled by √(DTE/365)) and the mirrored call spread; score = market credit (after 10% slippage) ÷ Black-76 fair value at that realised vol ("how rich is the premium vs realised risk"). Open the top-ranked candidates (≤3 open positions, one per underlying), lots sized so max loss ≤ 1% of capital (skip if even 1 lot is larger), hold 5 trading days then exit at the close (always before expiry; stock options are physically settled), halts per §6 (daily 2%, weekly 4%, 8% drawdown). Assumed capital ₹10L (NOT set by the human). Costs: config/costs.yaml (unverified), 4 orders per spread.
Data/period: IS = entries 2024-12-23→2025-12-12 (first 20 trading days = vol warm-up; exits ≤ 2025-12-31); OOS = entries 2026-01-01→2026-12-04, run ONCE (exits ≤ 2026-12-18).
Variants (all fixed now): M0 rank by edge (primary); M1 random selection control (10 seeds, same filters/sizing — tests whether "picking the best" adds anything); M2 M0 + stop at 60% of max loss; M3 M0 with edge ≥ 1.0; M5 NIFTY only; M6 indices only; M7 stocks only. IS-only sensitivities: z_short 0.8/1.2, hold 3/8, slip 5%/15%, lookback 15/30, max_positions 1, 2× costs.
Validation gates (fixed now, IS then OOS): ≥100 trades, PF ≥ 1.3, expectancy > 0 and PF > 1 at 2× costs, max drawdown ≤ 10% of capital, M0 beats the random-control median in net PnL and PF, ±20%-type sensitivities stay profitable. Fail any gate → NO VALIDATED STRATEGY; no re-tuning on OOS.
Disclosures: (1) I already saw S1's 2026 NIFTY results (a bearish/volatile year with several 3–4% falls), so OOS is not information-free for design. (2) No ban list, no earnings/event calendar, no bid/ask: stock-option fills at EOD close ± 10% slippage are an assumption. (3) One-sided pre-selection: index and stock chains use the bhavcopy's own strike set. (4) Directional-view rule (§6 'never two positions on the same directional view'): up to 3 simultaneous spreads on different underlyings is my interpretation; max_positions=1 is reported as a sensitivity. NEEDS HUMAN DECISION.
S2 integrity fix (2026-12-18, found during IS review BEFORE any OOS run): exit buy-back with 10% slippage on both legs could exceed the spread width (trade losses > defined max loss, e.g. ITC R −1.42). Capped buy-back at width (a vertical spread cannot be worth more than its width); regression test test_loss_never_exceeds_defined_max_loss_plus_costs. All S2 numbers below use the fixed code.

## S2 RESULTS (copied from backtests/results/compare_multi_{is,oos}_20261218.txt; reproduce: python -m src.analytics.compare_multi --window is --sens --seeds 10 / --window oos --seeds 10)
Assumptions: capital ₹10L (not set by human), slippage 10% of premium per leg per fill, unverified costs, 1% risk sizing, ≤3 positions, halts on.
### In-sample (entries 2024-12-23→2025-12-12)
| variant | trades | net ₹ | exp ₹/tr | exp R | PF | win | avg loss ₹ | maxDD ₹ (% of ₹10L) |
|---|---|---|---|---|---|---|---|---|
| M0 rank by edge | 39 | -81,306 | -2,085 | -0.241 | 0.03 | 15% | -2,547 | 81,499 (8.1%) |
| M2 rank + stop 0.6 | 46 | -81,137 | -1,764 | -0.201 | 0.05 | 22% | -2,379 | 81,248 (8.1%) |
| M3 rank, edge>=1.0 | 49 | -82,763 | -1,689 | -0.210 | 0.06 | 31% | -2,584 | 83,373 (8.3%) |
| M5 NIFTY only | 13 | -1,465 | -113 | -0.011 | 0.79 | 62% | -1,415 | 4,333 (0.4%) |
| M6 indices only | 23 | -5,787 | -252 | -0.028 | 0.61 | 61% | -1,666 | 7,197 (0.7%) |
| M7 stocks only | 34 | -86,418 | -2,542 | -0.294 | 0.03 | 12% | -2,963 | 86,418 (8.6%) |
| M1 RANDOM control (10 seeds) | – | net: median -83,880, min -95,273, max -80,453 | | | PF median 0.04 | | | |
| M0 z_short 0.8 | 59 | -90,167 | -1,528 | -0.178 | 0.08 | 36% | -2,588 | 90,167 (9.0%) |
| M0 z_short 1.2 | 52 | -81,503 | -1,567 | -0.192 | 0.02 | 15% | -1,898 | 81,503 (8.2%) |
| M0 hold 3 | 36 | -84,699 | -2,353 | -0.278 | 0.02 | 17% | -2,874 | 85,026 (8.5%) |
| M0 hold 8 | 54 | -82,242 | -1,523 | -0.195 | 0.08 | 28% | -2,280 | 82,242 (8.2%) |
| M0 slip 5% | 85 | -86,266 | -1,015 | -0.129 | 0.17 | 41% | -2,072 | 86,266 (8.6%) |
| M0 slip 15% | 39 | -85,326 | -2,188 | -0.249 | 0.01 | 13% | -2,537 | 85,326 (8.5%) |
| M0 lookback 15 | 48 | -93,710 | -1,952 | -0.240 | 0.05 | 25% | -2,734 | 93,710 (9.4%) |
| M0 lookback 30 | 75 | -82,840 | -1,105 | -0.136 | 0.12 | 32% | -1,841 | 83,377 (8.3%) |
| M0 max_positions 1 | 47 | -44,001 | -936 | -0.113 | 0.12 | 26% | -1,428 | 45,361 (4.5%) |
| M0 2x costs | 34 | -82,985 | -2,441 | -0.283 | 0.02 | 12% | -2,829 | 82,985 (8.3%) |

IS skips/data failures: skip_size_below_1_lot 1,391 (candidates whose one lot risks >1% of ₹10L), data_failure_no_exit_marks 2, 8% drawdown halt hit 2025-04-04 (entries stop after that). Diagnostic (halts off, IS only, not selection): no friction (slip 0%, costs 0) → 135 trades, gross −₹11,239, 62% win ⇒ NO gross edge even before friction; slip 10% alone → gross −₹178,922; real costs add ≈₹15–16k.
### Out-of-sample (entries 2026-01-01→2026-12-04; run once)
| variant | trades | net ₹ | exp ₹/tr | exp R | PF | win | avg loss ₹ | maxDD ₹ (% of ₹10L) |
|---|---|---|---|---|---|---|---|---|
| M0 rank by edge | 52 | -83,986 | -1,615 | -0.196 | 0.08 | 46% | -3,250 | 85,006 (8.5%) |
| M2 rank + stop 0.6 | 53 | -89,371 | -1,686 | -0.210 | 0.08 | 43% | -3,233 | 89,855 (9.0%) |
| M3 rank, edge>=1.0 | 64 | -88,673 | -1,386 | -0.169 | 0.10 | 45% | -2,829 | 89,157 (8.9%) |
| M5 NIFTY only | 7 | +4,695 | +671 | +0.082 | 4.20 | 86% | -1,467 | 1,467 (0.1%) |
| M6 indices only | 9 | +4,858 | +540 | +0.067 | 3.11 | 78% | -1,153 | 2,307 (0.2%) |
| M7 stocks only | 50 | -94,889 | -1,898 | -0.228 | 0.05 | 42% | -3,461 | 95,374 (9.5%) |
| M1 RANDOM control (10 seeds) | – | net: median -82,830, min -87,269, max -78,759 | | | PF median 0.05 | | | |

OOS: skip_size_below_1_lot 1,807; 8% drawdown halt hit 2026-06-05. NIFTY-only/indices-only are positive on 7/9 trades (sign flipped vs IS −1,465/−5,787): far below the 100-trade gate, treated as noise.
**Gate outcome: NO VALIDATED STRATEGY.** M0 fails ≥100 trades (39 IS/52 OOS), PF≥1.3 (0.03/0.08), drawdown ≤10% only because the 8% halt stops trading, and does not beat the random control (OOS M0 −83,986 vs random median −82,830, range −87,269…−78,759; IS M0 −81,306 vs median −83,880, range −95,273…−80,453). Cross-sectional 'best underlying' ranking by premium richness adds no demonstrable value.
S2 configs tried: 7 variants + 10 random seeds ×2 windows + 10 IS sensitivities.

## S3 PRE-REGISTRATION (futures signal research) — written BEFORE any S3 run (human: "find the best strategy to make profit")
Why: S1/S2 root cause = option-spread edge ≈ 0 before friction while friction (slippage, 4 fills/spread) is large (RCA-20261218-02). Futures have far lower friction (≈0.05% STT sell side + ~1–3 bps spread), so test directional/relative-value signals on liquid futures instead.
Data: NSE official F&O bhavcopy futures rows (STF/IDF), 2024-11-21→2026-12-18 (data/raw/fo_fut, fetch log shows holidays).
Stage 1 (signal research, no position caps): each day t rank the top-60 futures by trailing 20-day traded value; long top 6 / short bottom 6 by signal; decision at close t, ENTER at close t+1 (lag 1), hold H days, exit at close, same contract, never into the last 3 days before expiry. Costs: real src/backtest/costs.py charges + 3 bps slippage per side (stress: 2× costs and 6 bps; lag 0).
Signals (7 cross-sectional + 1 time-series; sign and holding period fixed now): REV1 −ret1d H=3; REV5 −ret5d H=5; MOM20 ret(t−20..t−1) H=10; MOM60 ret(t−60..t−5) H=20; OIPRICE ret5d with sign by dOI5d (OI-confirmed moves continue, OI-unconfirmed fade) H=5; BASIS −z(annualised basis) H=5; LOWVOL −vol20 H=20; TS-NIFTY long NIFTY if close>50d SMA else flat.
IS decisions 2025-03-03→2025-12-31; OOS decisions 2026-01-01→2026-12-18, run ONCE. 8 hypotheses ⇒ multiple-testing risk: gates fixed now:
(1) IS net mean > 0 with t ≥ 2.0 AND random-rank permutation p ≤ 0.05 (200 shuffles); (2) OOS net mean > 0 and t ≥ 1.0; (3) still > 0 at 2× costs in IS and OOS; (4) positive at lag 0 and lag 1; (5) avg over start offsets > 0. Fail → NOT VALIDATED. Expected false positives under the null with 7 tests at t≥2 ≈ 0.3 — a pass would still need paper-trading confirmation (≥20 days, §7).
Disclosures: 2026 results of S1/S2 already seen (OOS not information-free); IS is only ~10 months (H=20 signals have ~10 periods ⇒ very low power); legs with >12% 1-day underlying moves are dropped; stage-2 constraints (≤3 positions, 1% risk, stops, margin) not yet applied.

## S3 RESULTS (backtests/results/xs_is_20261218.txt, xs_oos_20261218.txt; reproduce: python -m src.research.run_xs --window is --perm 200 / --window oos). Top-60 liquid futures, long 6 / short 6, 3 bps slippage per side + real charges.
### In-sample (decisions 2025-03-03→2025-12-31)
| signal | n | net bps/period | gross bps | t | hit | Sharpe | avg-offset net bps | 2x cost net bps | lag0 net bps | perm p | dropped legs |
|---|---|---|---|---|---|---|---|---|---|---|---|
| REV1 (-ret1d), H=3 | 68 | -9.1 | +3.3 | -0.84 | 41% | -0.93 | -13.7 | -21.4 | -31.1 | 0.338 | 2 |
| REV5 (-ret5d), H=5 | 40 | -0.9 | +11.5 | -0.05 | 52% | -0.06 | -9.5 | -13.3 | -12.2 | 0.224 | 4 |
| MOM20 (ret t-20..t-1), H=10 | 20 | +4.5 | +17.0 | +0.09 | 60% | +0.11 | -0.9 | -8.0 | +39.6 | 0.289 | 6 |
| MOM60 (ret t-60..t-5), H=20 | 10 | -71.1 | -58.7 | -0.72 | 30% | -0.81 | -70.7 | -83.5 | -127.3 | 0.806 | 4 |
| OIPRICE (ret5d, sign by dOI5d), H=5 | 40 | -24.6 | -12.2 | -1.51 | 48% | -1.70 | -14.8 | -37.0 | -18.7 | 0.821 | 6 |
| BASIS (-z annualised basis), H=5 | 40 | -31.1 | -18.7 | -1.77 | 35% | -1.99 | -32.2 | -43.4 | -27.9 | 0.891 | 4 |
| LOWVOL (-vol20), H=20 | 10 | -93.1 | -80.6 | -1.67 | 30% | -1.87 | -129.8 | -105.5 | -123.2 | 0.905 | 6 |
TS-NIFTY trend (long NIFTY index if close>50d SMA, else flat; NIFTY index returns as futures proxy): {'n': 206, 'flips': 13, 'mean_bps_day': 2.8858, 't': 0.7095, 'ann_ret': 0.0594, 'buyhold': 0.1664, 'sharpe': 0.7848}
### Out-of-sample (decisions 2026-01-01→2026-12-18; run once)
| signal | n | net bps/period | gross bps | t | hit | Sharpe | avg-offset net bps | 2x cost net bps | lag0 net bps | perm p | dropped legs |
|---|---|---|---|---|---|---|---|---|---|---|---|
| REV1 (-ret1d), H=3 | 78 | -20.8 | -8.5 | -1.58 | 38% | -1.64 | -15.0 | -33.1 | -19.3 |  | 3 |
| REV5 (-ret5d), H=5 | 47 | -69.0 | -56.7 | -2.90 | 32% | -3.00 | -44.7 | -81.3 | -55.1 |  | 2 |
| MOM20 (ret t-20..t-1), H=10 | 23 | +20.9 | +33.3 | +0.48 | 61% | +0.50 | -2.6 | +8.6 | +2.3 |  | 3 |
| MOM60 (ret t-60..t-5), H=20 | 11 | +91.8 | +104.2 | +0.95 | 73% | +1.02 | +78.3 | +79.4 | +91.8 |  | 2 |
| OIPRICE (ret5d, sign by dOI5d), H=5 | 47 | +5.3 | +17.6 | +0.29 | 40% | +0.30 | -5.0 | -7.1 | -0.6 |  | 2 |
| BASIS (-z annualised basis), H=5 | 47 | +1.4 | +13.7 | +0.07 | 49% | +0.07 | -6.5 | -10.9 | -8.5 |  | 1 |
| LOWVOL (-vol20), H=20 | 11 | -49.7 | -37.6 | -0.61 | 45% | -0.65 | -65.7 | -61.9 | -28.7 |  | 1 |
TS-NIFTY trend (long NIFTY index if close>50d SMA, else flat; NIFTY index returns as futures proxy): {'n': 237, 'flips': 24, 'mean_bps_day': -1.165, 't': -0.3356, 'ann_ret': -0.0276, 'buyhold': -0.0155, 'sharpe': -0.346}
**Gate outcome: NO VALIDATED SIGNAL.** In-sample, no signal has net mean > 0 with t ≥ 2 and permutation p ≤ 0.05 (best: MOM20 +4.5 bps, t 0.09, p 0.29). OOS: only MOM20/MOM60/OIPRICE/BASIS are positive, none with t ≥ 1 except MOM60 (t 0.95 on 11 periods, and −71 bps in-sample: sign flips); REV5 is significantly NEGATIVE OOS (t −2.90) while ≈0 in-sample ⇒ the sign of short-term effects is unstable across regimes. TS-NIFTY trend: IS +5.9% vs buy&hold +16.6%; OOS −2.8% vs buy&hold −1.6%. Per the pre-registered rule nothing is promoted and nothing is re-signed or re-tuned after seeing OOS (flipping REV5 would be fitting to OOS). Gross edge per period is 3–17 bps vs round-trip friction ≈13 bps (IS).

## S4 PRE-REGISTRATION (2026-12-18, new connector data: NSE index files incl. India VIX; written BEFORE any VIX analysis was run)
Source: https://archives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv (same NSE index data the NSE connector exposes; EOD close only). 513 days downloaded, 0 missing. India VIX = NSE's 30-day implied-vol index for NIFTY options (annualised %). First time we have a REAL implied-vol series (S1's edge filter used trailing realised vol as a stand-in).
Question: does selling NIFTY volatility have a measurable premium, and does a VIX-based gate isolate it? Only if H1 passes IS do we build any trade on it.
- H1 (unconditional VRP): every 5th trading day t, VRP_t = VIX_t/100 − RV_fwd, RV_fwd = zero-mean annualised (√252) stdev of NIFTY 50 close-to-close log returns over days t+1..t+5. Non-overlapping, so t-stat on mean VRP is valid.
- H2 (conditional): same, restricted to days with VIX_t/(RV trailing 20d, same definition) ≥ 1.2.
- Gates: IS (2024-11-21→2025-12-31): mean VRP > 0 with t ≥ 2 and ≥ 30 obs for H1; H2 must also beat H1's mean and have ≥ 15 obs. OOS 2026: mean VRP > 0 (t ≥ 1), run ONCE. A mean VRP > 0 is NECESSARY, not sufficient: real trade P&L must also clear costs/slippage and tail losses (S1 lost via 2 big breaches despite PF 3.0 IS).
- Disclosure: 2026 NIFTY realised vol (~15%) was seen earlier; OOS is not information-free.

## S4 RESULTS (backtests/results/vrp_is_oos_20261218.txt; reproduce: python -m src.research.vrp --oos). Real India VIX vs forward 5-day realised NIFTY vol, non-overlapping.
| window | H1 mean VRP (vol-pts) | t | hit>0 | H2 (VIX/RVback≥1.2) mean | n(H2) |
|---|---|---|---|---|---|
| IS 2024-11-21→2025-12-31 | +2.9 to +3.1 (5 phases) | 4.3–5.0 | 84–88% | +3.30 (t 9.2) | 31 |
| OOS 2026 (once) | +1.3 to +1.6 (5 phases) | 1.7–2.0 | 55–67% | +1.89 (t 1.71) | 17 |
Gate outcome: H1 PASSES (IS t≥2, n≥30; OOS mean>0 t≥1). H2 passes its IS gate, and in OOS is again higher than its complement (1.89 vs 1.03) but not significantly. Conclusion: a real, persistent NIFTY variance risk premium exists (implied ≈ 13–15%, realised ≈ 10–14%), but it SHRANK from ~3.0 to ~1.4 vol-pts OOS (≈22% → ≈9% of implied vol).
What this does NOT show: that a tradeable P&L exists. Premium ≈ 9% of option value OOS vs modelled 5% slippage + STT/charges + tail losses; VIX is a 30-day IV, weekly-option IV differs; EOD only (no bid/ask). S1 IS PF 3.0 / OOS PF 0.45 is consistent with this premium shrinking while tail losses stayed. NOT a promotion: no trade rule validated; the next step (VIX-gated trade backtest) is a NEW pre-registration, not run.

## S5 PRE-REGISTRATION (2026-12-18; written BEFORE the gate was coded or run): VIX-gated NIFTY bull-put spread
Rule: S1 baseline exactly (otm 2%, width 100, slippage 5%, hold to expiry, entry close of first day after expiry, ₹5L assumed capital, no stops/filters) PLUS one entry gate fixed now, taken from S4's H2: enter only if VIX(prior trading day close)/RV20(through prior day close) ≥ 1.2, RV same definition as S4 (zero-mean, √252). No other variant, no tuning of 1.2. Skipped weeks = no trade.
Controls: (C1) baseline = all S1 trades in the same window; (C2) random subsets of the baseline trades with the same count as gated trades, 2000 draws → where the gated net PnL ranks (p = share of random subsets ≥ gated); this separates "gate adds information" from "fewer trades".
Gates: IS (entry & expiry ≤ 2025-12-31): net > 0, PF > 1.3, n ≥ 20, C2 p ≤ 0.10, still net > 0 at 2× costs. OOS 2026 (once): net > 0, PF > 1.0, and net PnL > baseline OOS (−₹16,569). Fail any → REJECTED; S1 stays disabled.
Power warning fixed now: IS gated n likely ~30, OOS ~15; a pass at n≈15 is weak evidence and would require ≥20 forward paper trades before any promotion (§7). Disclosure: S1 OOS/IS results and the 2026 VIX/RV behaviour are already seen.

## S5 RESULTS (backtests/results/s5_gate_is_20261218.txt, s5_gate_oos_20261218.txt; reproduce: python -m src.research.run_vrp_gate --window is|oos). Gate: VIX(t−1)/RV20(t−1) ≥ 1.2, otherwise S1 baseline unchanged.
| window | variant | trades | net ₹ | PF | win | worst trade ₹ | 2× costs net ₹ | C2 p (random subsets, same n) |
|---|---|---|---|---|---|---|---|---|
| IS | baseline (all weeks) | 58 | +7,055 | 3.01 | 95% | — | | |
| IS | VIX-gated | 31 | +4,645 | ∞ (no losers) | 100% | — | +3,099 | **0.334** |
| OOS | baseline | 49 | −16,569 | 0.45 | 88% | −6,422 | | |
| OOS | VIX-gated | 17 | −2,498 | 0.61 | 88% | −6,422 (2026-09-23) | −3,385 | 0.429 |
Gate outcome: **S5 REJECTED.** IS: net/PF/n/2× all pass, but the pre-registered C2 control FAILS (p 0.334 > 0.10): 31 random baseline trades earn a median ₹3,636 vs the gate's ₹4,645, so IS cannot distinguish the gate from simply trading fewer weeks (the gate did avoid both IS breaches, but 31 trades with 2 rare events is not enough to show it is not luck). OOS (informational after the IS failure): −₹2,498, PF 0.61, fails net > 0 and PF > 1; it does beat the baseline loss (−₹16,569) and the random-subset median (−₹6,842) but not significantly (p 0.43), and it still takes the full −₹6,422 max loss on 2026-09-23 (VIX/RV gate open). Edge ratio is not the problem; defined-risk tail events occur at roughly 1-in-8 weeks OOS (6/49) versus 2/58 IS.
Process disclosures: (1) S5's OOS was run twice: first on a buggy engine (below), then re-run after the fix with identical rules; the gate and thresholds were not touched in between. (2) ENGINE BUG FOUND (RCA-04): `eod_spread.run` built its expiry list from every contract row, including far-dated contracts that NSE had re-dated (e.g. phantom 2026-03-26), so "next expiry" and entry-day selection changed with the amount of history loaded (full load: OOS 48 trades −₹10,645; windowed load: 49 trades −₹16,569). Fixed: an expiry counts only if that contract traded ON its expiry date; regression test added. After the fix every load window gives OOS 49 / −₹16,569 (matches documented S1) and IS 58 trades +₹7,055, PF 3.01 (previously documented +₹7,024, PF 3.00: tiny drift from the corrected entry/expiry dates; no conclusion changes). Not re-checked: whether S2's `multi_spread.py` has the same expiry construction.

## CORRECTION R2 (2026-12-20): S4 and S5 re-run after 3 weekend special sessions were restored to the data store
Cause (D-005): the trading calendar built from two NSE sources found 3 sessions on weekends (2025-02-01 Sat Budget day, 2026-02-01 Sun Budget day, 2026-11-08 Sun Muhurat) that earlier downloads had skipped. Data: 516 trading days now (was 513). Code, thresholds and gates were NOT changed; only the data became complete. Files: backtests/results/vrp_is_oos_r2_20261220.txt, s5_gate_is_r2_20261220.txt, s5_gate_oos_r2_20261220.txt.
Disclosure: this is a SECOND look at OOS for S4 and S5 with identical rules; it is a data-completeness re-run, not a tuning step, but it is a second look and is counted as such.
| item | before | after (R2) | verdict effect |
|---|---|---|---|
| S4 H1 IS (phase 0) | +2.96 vol-pts, t 4.3–5.0 | +2.96, t 4.85 | none |
| S4 H1 OOS (phase 0..4) | +1.25..+1.53, t 1.55–2.03 | +1.25..+1.53, t 1.55–2.03 | none: premium positive, weak |
| S4 H2 OOS: ratio ≥ 1.2 vs complement | **1.89 vs 1.03** | **1.31 vs 1.47** | **REVERSAL. The earlier claim "high VIX/RV ratio carries a larger premium OOS" is WITHDRAWN.** In R2 the complement is larger; both t ≈ 1.5. IS H2 (3.39 vs 2.22) still holds, OOS does not confirm. |
| S5 IS gated | 31 trades +₹4,645, C2 p 0.334 | 32 trades +₹5,099, no losers, 2× costs +₹3,501, C2 p **0.270** | still fails C2 (> 0.10): S5 stays REJECTED |
| S5 OOS gated | 17 trades −₹2,498, PF 0.61, C2 p 0.429 | identical | none |
Lesson recorded as D-005: a conclusion drawn on an incomplete data store flipped sign when 3 of 516 days were added (S4 H2 OOS has only 17 gated observations; one day moves it). Treat any n<20 split as unstable.
Excluded from both IS and OOS (never silent): the S1 entry of 2025-12-31 (straddles the split; expiry 2026-01-06).

## S6 PRE-REGISTRATION (2026-12-20; written BEFORE any S6 code ran): NIFTY next-day / next-week direction from option & futures positioning (EOD)
Why (case): S1–S5 failed on option SELLING; S3 tested single-stock futures signals. No test yet of NIFTY direction from index-derivatives positioning, which is derivable from data already held (fo_idx IDF/IDO, ind VIX). Intraday/IV data does not exist for us (D-012), so this is the only unexplored EOD family.
Signals, all known at close of day t, using only data of day ≤ t: (A) PCR_OI = Σ put OI / Σ call OI over all NIFTY option contracts that day; (B) basis_dev = (nearest-expiry NIFTY future settle / spot − 1) minus its trailing 60-day mean (needs ≥40 prior days else UNKNOWN, row dropped and counted); (C) VIX 1-day % change; (D) buildup = near-month futures ΔOI% × sign(NIFTY return t).
Targets: forward NIFTY log return close t → t+1 (h=1) and t → t+5 (h=5, NON-overlapping: every 5th day only, to avoid fake significance).
Test: Pearson t of signal vs forward return and mean forward return of top vs bottom tercile; 4 signals × 2 horizons = 8 tests, so the bar is |t| ≥ 2.8 (≈ Bonferroni 0.05/8, two-sided) AND the same sign in both halves of IS AND top-minus-bottom tercile spread has the same sign as the correlation. Anything less = NO SIGNAL. IS = data ≤ 2025-12-31 (the 2025-12-31 forward window straddle is dropped and listed). OOS 2026 is touched once, only for a signal that passes IS, with bar: same sign and t ≥ 1.65 one-sided. No parameter is tuned after seeing results. A passing signal would still need a costed, tradeable construction pre-registered separately (this trial tests information only, not PnL).
Power warning: IS has ≈ 280 days: h=1 n≈280, h=5 n≈56. Small effects are undetectable; a null here means "no large effect", not "no effect". Disclosure: S1–S5 results were seen; the 4 signals are standard textbook ideas chosen before looking at their data; no earlier test used these signals.

## S6 RESULTS (2026-12-20; backtests/results/s6_is_20261220.txt; reproduce: python -m src.research.s6_positioning)
516 trading days used, 0 dropped. IS only; OOS NOT run (pre-registration allows OOS only for a signal that passes IS).
| signal | h | n | t | tercile spread bps | t half1 / half2 |
|---|---|---|---|---|---|
| A PCR_OI | 1 | 277 | 0.99 | +12.6 | 1.04 / 0.38 |
| A PCR_OI | 5 | 56 | 0.33 | +8.8 | −0.03 / 0.71 |
| B basis_dev | 1 | 237 | 0.01 | +8.2 | 0.59 / −0.82 |
| B basis_dev | 5 | 48 | 0.71 | +101 | 0.72 / 0.03 |
| C VIX 1d chg | 1 | 276 | 1.62 | +3.8 | 1.69 / −1.04 |
| C VIX 1d chg | 5 | 55 | −1.05 | −15.0 | −0.83 / −0.41 |
| D buildup | 1 | 262 | −0.71 | −4.2 | −0.78 / −0.01 |
| D buildup | 5 | 50 | 2.06 | +57.2 | 1.61 / 1.35 |
Outcome: **NO SIGNAL (0 of 8 reach |t| ≥ 2.8).** Closest: D buildup h=5 t 2.06 (same sign in both halves), which would not survive the 8-test correction (uncorrected p≈0.04, expected to appear by chance in ~1 of 8 tests). Not promoted, not tuned, not chased with variants.
Caveats (disclosed): (1) the last 1–5 IS rows' forward returns use early-2026 prices (boundary straddle); the code does not drop them as the pre-registration said — impact is ≤5 of 277 rows and no result is near the bar, so the verdict cannot change, but the deviation is recorded. (2) Power is low (h=5 n≈50): this rules out large effects only. (3) Strategy registry: S6 added as NOT_VALIDATED.

## S7 PRE-REGISTRATION (2026-12-20; written BEFORE the stop was coded or run): mark-to-market stop on the S1 bull-put spread ("fix the losing-trade logic")
Case it answers: every S1 OOS loser (6 of 49, −₹5.3k to −₹6.4k each, rca/LOSS_LEDGER.md) was held to expiry with NO exit rule; one such loser erases ~20 winners (avg win ₹318 vs avg loss ₹5,040). PROMPT §6 requires an exit rule on every position. The only stop tested so far (F1, spot closes ≤ short strike, RCA-01) was harmful, but it keyed on spot, not on the spread's own price. Untested: exit on the position's mark.
Rule (one value, fixed now, no sweep): S1 baseline exactly (otm 2%, width 100, slippage 5%, entry first day after expiry, ₹5L assumed) PLUS: at any daily close before expiry, if buy-back cost of the spread (short close ×(1+5%) − long close ×(1−5%)) ≥ 3.0 × credit received (i.e. loss ≥ 2× credit), exit at that close with the same slippage and full costs. 3.0 is a GUESS (standard "2× credit" stop; no case supports it over other values).
Success (IS, entry & expiry ≤ 2025-12-31): net > 0, PF > 1.3, and worst trade smaller than baseline's worst; OOS 2026 (touched once): net > 0, PF > 1.0, net > baseline OOS (−₹16,569), worst trade smaller than baseline's (−₹6,422). 2× costs must stay net > 0 IS. Any miss = REJECTED. n will be 58 IS / 49 OOS: below the 100-trade promotion gate (§7), so even a pass is only "candidate; needs ≥20 forward paper trades".
Honesty checks fixed now: (1) report how many trades the stop fired on and what fraction of fired stops ended worse than the baseline's result for the same trade (stops that locked a loss which would have recovered); (2) report any stop where marks were missing (not guessed; stop skipped and counted); (3) stop evaluated on closes only, so an overnight gap can pass through it; report realised loss on stopped trades vs the width-defined maximum.

## S7 RESULTS (2026-12-20; backtests/results/s7_mtm_is_20261220.txt; reproduce: python -m src.research.run_mtm_stop --window is)
IS only (excluded from both windows: the 2025-12-31 entry, which straddles the split). **OOS NOT run** (pre-registration: only after an IS pass).
| variant | trades | net ₹ | PF | win | worst trade ₹ | 2× costs net ₹ |
|---|---|---|---|---|---|---|
| baseline (hold to expiry) | 58 | +7,055 | 3.01 | 95% | −2,445 | |
| MTM stop ×3.0 | 58 | **−10,972** | **0.44** | 79% | −6,102 | −14,613 |
Stop fired on 12/58 trades; 11 ended worse than holding to expiry, 1 better. Fails every pre-registered IS criterion (net>0, PF>1.3, smaller worst trade). **S7 REJECTED.** Mechanism (observed, not assumed): the stop level is hit on a down-day mark that later recovers; at close, with 5% slippage and full costs, the stop converts recoverable drawdowns into realised losses. Counted loss on stopped trades averaged ≈ −₹1.6k vs +₹0.2k for the same trades held. Combined with F1 (spot stop, RCA-01) this is two close-based stops rejected; no further stop variants will be tried on EOD data (each extra variant is multiplicity without new information).
Disclosure: multiplier 3.0 was a GUESS fixed before the run; no other value was run.

## S8 PRE-REGISTRATION (2026-12-21; written BEFORE any minute bar was downloaded or any ORB code was run): Opening Range Breakout, NSE cash equities, NIFTY 100
Source of the rules: the human's description (voice call 2026-12-21, unverified transcript) and the human's written decisions (cash equities, ₹50,000 capital, NIFTY 100, Angel One minute bars, costs on every trade). Detailed plan: docs/ORB_PLAN.md. Every number not marked SPEC is a GUESS.
Universe: the 100 constituents of NIFTY 100 as listed by NSE on 2026-12-21 (data/ref/nifty100_universe.csv). SURVIVORSHIP BIAS (disclosed): today's members were chosen by past performance; stocks that fell out are absent, so results are flattered. Not correctable with the data we have.
Data: Angel One SmartAPI one-minute bars, 2021-01-01 → 2026-12-18 (≈ 6 years; chosen for download cost, not for results). A stock-day is USABLE only with all 375 bars (09:15–15:29). Partial days, empty windows and errors are excluded AND counted per stock; missing minutes are never filled. Any single-day open-vs-previous-close move > 20% marks that stock-day UNKNOWN (possible unadjusted corporate action) and excludes it.
Split (fixed now): TRAIN 2021-01-01 → 2024-12-31 (tuning allowed here only), TEST 2025-01-01 → 2026-12-18 (touched once, with the single cutoff chosen on TRAIN).
Rule per stock per day:
1. Range = high and low of the 15 one-minute bars 09:15–09:29. Skip the day if (high − low)/open of 09:15 > R, where R is chosen on TRAIN from the FIXED grid {0.5%, 0.75%, 1.0%, 1.5%, 2.0%} (5 variants, all logged; best by TRAIN net after costs with ≥ 300 TRAIN trades; ties → smaller R).
2. Signal: aggregate minute bars into 5-minute candles (09:30–09:34 is the first). A candle whose CLOSE is above the range high ⇒ long; below the range low ⇒ short. First signal of the day only; no signals after 14:45 (SPEC §6).
3. Entry: the OPEN of the 1-minute bar right after the signal candle closes, plus slippage 0.03% against us (GUESS; 0% and 0.10% are reported as sensitivity only, not used to choose).
4. Stop: the opposite side of the range, checked on every 1-minute bar from the entry bar on; if a bar's range touches the stop, we are stopped (stop assumed hit first within the same bar: safe default). If a bar OPENS beyond the stop, exit at that open (gap), else at the stop price, both with slippage 0.03% against us.
5. Exit: any open position is closed at the OPEN of the 15:15 bar (SPEC §6: flat by 15:15), slippage as above. Nothing is carried overnight.
6. Size: qty = floor(₹500 / stop distance per share) (1% of ₹50,000, SPEC), then capped so qty × entry price ≤ cash still free (no leverage, GUESS; the human did not specify MIS leverage). qty < 1 ⇒ skip and count.
7. Costs charged on EVERY trade, wins and losses, both legs: config/costs.yaml section `equity_intraday` — UNVERIFIED rates written from memory on 2026-12-21; every result is reported with costs and without, and flagged COSTS_UNVERIFIED until the human checks them against the broker's charge sheet.
Two stages: A = every stock independently (trade statistics, unconstrained by capital); B = portfolio under PROMPT §6 with ₹50,000: ≤ 3 open positions, no more than the free cash, 2 consecutive losses ⇒ no more entries that day, 2% daily loss (₹1,000) ⇒ halt. If several stocks signal in the same minute, take the one with the smaller range/open first. B is the headline; A is context.
Gates (TEST, once): ≥ 300 trades in stage B over TRAIN+TEST combined is NOT required (power note: stage B may produce fewer, in which case the result is INSUFFICIENT DATA, never a pass); net after costs > 0; profit factor ≥ 1.3 (GUESS); 2× costs still net > 0; max drawdown ≤ 8% of capital (SPEC); TEST result better than a random-entry control (same stocks/days, entry at a random 5-minute candle, same stop distance and exit, 1,000 draws; p ≤ 0.10). Any miss ⇒ REJECTED. A pass would still require ≥ 20 forward paper trades (PROMPT §7).
Report (after costs, with the no-cost figure beside it): trades, win rate, average win/loss in R, profit factor, expectancy, max drawdown, worst losing streak, total costs, and the count of days/trades skipped by EACH rule (wide range, no signal, after 14:45, qty < 1, no cash, partial or UNKNOWN stock-days).

### S8 AMENDMENT 1 (2026-12-21, after a 2-window SBIN download test, BEFORE any ORB code or result existed)
Observed in real data (SBIN, 2026-11-01→12-18, backtests/results/ not applicable; raw files data/raw/min1/SBIN): most days are continuous 09:15–15:14 (360 bars) followed by a gap and ONE stray bar (15:29 on 2026-11-02…12-04; 15:38/15:39 on 2026-12-07…12-17); 2026-12-08 and 2026-12-18 are continuous 09:15–15:29 (375 bars); the 2026-11-08 Sunday special session has 56 bars. So the earlier "375 bars per day" assumption was wrong, and bars from 15:15 on are not reliably present.
Amendment (the rule is made to fit what the data can support; the strategy rules are otherwise unchanged): (a) a stock-day is USABLE only if every minute 09:15–15:14 is present (360 bars); bars at or after 15:15 are ignored and counted; (b) the 15:15 exit is executed at the CLOSE of the 15:14 bar (the last price known when 15:15 arrives), slippage as before; (c) the stop is checked on bars up to 15:14 only. Everything else in S8 stands. No ORB result had been computed when this was written.

### S8 AMENDMENT 2 (2026-12-22, written BEFORE any ORB result was computed on real data; at the user's explicit "go")
Why: the cloud download is throttled by Angel One (about 3 windows/min), so only 22 of the 100 stocks had all 78 windows when the user chose, in writing, to backtest on the finished stocks for now.
Universe (fixed by data completeness and data quality ONLY, never by performance; no ORB result existed): the 22 stocks whose downloads finished first, minus any stock with fewer than 70% usable days of days seen (threshold set after seeing the quality table at backtests/results/s8_quality_20261222.txt and before any result). Excluded by that rule: BAJAJHLDNG (288/1474 usable), BOSCHLTD (413/1474). Final 20, listed in data/ref/s8_universe_20.txt: ABB ADANIENSOL ADANIENT ADANIGREEN ADANIPORTS ADANIPOWER AMBUJACEM APOLLOHOSP ASIANPAINT AXISBANK BAJAJ-AUTO BAJAJFINSV BAJFINANCE BANKBARODA BEL BHARTIARTL BPCL BSE CHOLAFIN DMART.
Everything else in S8 + Amendment 1 stands: TRAIN 2021-01-01..2024-12-31 chooses R from the fixed grid by best stage-B TRAIN net after costs with >=300 trades, else INSUFFICIENT DATA; TEST 2025-01-01..2026-12-18 is run ONCE with that R; gates on TEST: net>0, PF>=1.3, 2x-cost net>0, max drawdown <=8%, random-entry control p<=0.10. The driver now also checks the 2x-cost gate in code (it was already a pre-registered gate; it had been left out of the printed GATES dict).
Limits stated in advance: a 20-stock subset of today's NIFTY 100 members (survivorship bias plus completion-order selection); costs are COSTS_UNVERIFIED (from memory, not the broker charge sheet); prices may be unadjusted for splits/bonuses (UNKNOWN, the 8 flagged days are excluded); a PASS is only a candidate and still needs >=20 forward paper trades. No tuning beyond the fixed R grid. Result will be reported whatever it is.

### S8 RESULT (2026-12-22): REJECTED. Data: 20 stocks (Amendment 2), 1-minute Angel One bars 2021-01-01..2026-12-18; prices possibly unadjusted for splits/bonuses (UNKNOWN); costs COSTS_UNVERIFIED.
TRAIN (2021-01-01..2024-12-31), stage-B portfolio after costs, all 5 pre-registered cutoffs logged: R=0.50% n=378 net -28,054 PF 0.60 | 0.75% n=1,344 net -62,807 PF 0.70 | 1.00% n=2,057 net -79,270 PF 0.71 | 1.50% n=2,687 net -79,573 PF 0.74 | 2.00% n=2,847 net -101,170 PF 0.69. No-cost PF 0.85-1.04. Selection rule (best net with >=300 trades) gave R=0.50% (least negative; still a loss).
TEST (2025-01-01..2026-12-18, run ONCE, R=0.50%): n=170, net -12,089, PF 0.55, win 37%, maxDD 24.4% of 50,000; no-cost net -2,501 PF 0.88; 2x-cost net -21,676 PF 0.34; random-entry control p(random >= real)=0.721; slippage 0.00% net -7,798 PF 0.68; slippage 0.10% net -22,164 PF 0.34.
GATES: net>0 FAIL, PF>=1.3 FAIL, 2x-cost net>0 FAIL, maxDD<=8% FAIL, control p<=0.10 FAIL -> REJECTED. Gross edge is negative even before costs on TEST. No parameter was changed after seeing TEST; the test window is now spent for S8.
Caveats: 20-stock subset of today's NIFTY 100 (completion-order, survivorship bias); 80 stocks not downloaded, so this is NOT a verdict on all 100. R=0.50% leaves few trades (wide_range skips most days).

## S9 / S10 PRE-REGISTRATION (2026-12-22; written BEFORE any S9/S10 code was run on real data). Candidates from outside research (docs/S9_S10_RESEARCH_PROMPT.md), chosen for a stated mechanism and for having a small pre-cost edge in independent studies, NOT from our data.
Honest prior: independent NSE studies find nearly all popular intraday setups lose after costs; we expect rejection and will report it as such. Same data, universe (data/ref/s8_universe_20.txt, 20 stocks), costs (config/costs.yaml, COSTS_UNVERIFIED), slippage 0.03%, sizing (qty=floor(500/stop distance), capped by cash, no leverage), portfolio rules (stage B: <=3 open, 2 consecutive losses stop the day, 2% daily loss halt), TRAIN 2021-01-01..2024-12-31, TEST 2025-01-01..2026-12-18 as S8.
Disclosure: the TEST window has already been used once, for S8 only. S9/S10 rules were fixed without seeing any S9/S10 result, but the analyst has seen S8 behaviour in 2025-2026; this is a forking-path risk and is why the TEST rule below is strict.
S9 GAP FADE. gap = open of 09:15 bar / previous USABLE trading day's close of 15:14 bar - 1; the previous usable day must be <=5 calendar days earlier, else skip (no_prev). If |gap| < G skip (no_gap). Trade AGAINST the gap (gap up => short, gap down => long). Entry: open of the 09:21 bar (after the 09:15-09:20 no-entry window) +/- slippage. Target: previous close; if the entry price is already at or beyond the target, skip. Stop: entry -/+ 0.5 x |open - previous close|. Exit: stop (assumed hit first inside a bar; gap open beyond stop exits at that open), target (exit at the target price, or at the bar open if it opens beyond it), else the close of the 15:14 bar. G in the FIXED grid {1%, 2%, 3%} (3 variants).
S10 OPEN = LOW / OPEN = HIGH. Look at the first 10 one-minute bars (09:15-09:24). If low == open of the 09:15 bar and high > open: LONG. If high == open and low < open: SHORT. Else skip. Entry: open of the 09:25 bar +/- slippage. Stop: 0.5% of the entry price. Exit: stop as above, else close of the 15:14 bar. One variant.
Selection (TRAIN only, 4 variants, all logged): a variant is a FINALIST only if stage-B TRAIN has >=300 trades, net after costs > 0, profit factor >= 1.3 and 2x-cost net > 0. No finalist => S9 and S10 are REJECTED on TRAIN and TEST stays untouched. More than one finalist => the one with the highest TRAIN net. Multiplicity: 4 variants were tried, so the TEST random-entry control must reach p <= 0.05 (stricter than S8's 0.10).
TEST (once, only for the finalist): gates net>0, PF>=1.3, 2x-cost net>0, max drawdown <=8% of 50,000, random-entry control p<=0.05 (random entry time, same side and stop distance, same stop/time exit). Any miss => REJECTED. A pass is only a candidate (needs >=20 forward paper trades).
Reported only, never used to select: slippage 0% / 0.10%, and brokerage 0.03% of turnover (eq_brokerage_pct) because the flat-fee assumption weighs heavily on a Rs 50,000 account.

### S9/S10 AMENDMENT 1 (2026-12-22, human instruction "handle splits, bonuses and dividends"; written BEFORE any S9/S10 result was seen; a first TRAIN run was stopped and its empty output discarded UNREAD)
Evidence on adjustment, from our own data (not an official list; FMP splits endpoint needs a higher plan and Alpha Vantage returns empty split and dividend lists even for BAJFINANCE, so no official source was available): Angel One minute prices are SPLIT/BONUS-ADJUSTED. Old prices sit at post-split levels (BAJFINANCE about 654 in 2022-03, BAJAJFINSV about 1,533 in 2022-03, ADANIPOWER about 15 in 2021-08) and no 20-stock series has a clean-ratio cliff. A scan of all 20 stocks found 113 overnight jumps of 6% or more; none match a clean split ratio except real market shocks (Adani selloffs 2023-01/02 and 2024-11, election day 2024-06-03, tariff crash 2025-04-07). Status: SPLIT_ADJUSTED = LIKELY (evidence-based, not verified against exchange records).
Dividends are NOT adjusted and no source is available: an ex-dividend date shows as a small gap down; large-cap yields are mostly under 1%, G >= 1% limits the effect, but a dividend gap would be faded toward an unreachable previous close. Disclosed limitation; results are reported with it.
Guard added in code (src/backtest/intraday_alt.py looks_like_corporate_action): a gap-fade day is skipped and counted as ca_suspect if the overnight jump is >= 10% AND prev_close/open matches a clean ratio (1.25, 4/3, 1.5, 2, 2.5, 3, 4, 5, 10) within 1.5%, in either direction. This can only remove days; it is a safety net, not a claim that adjustments are missing. All other S9/S10 rules unchanged.

### S9/S10 RESULT (2026-12-22): both REJECTED on TRAIN; TEST window NOT touched. Data: 20 stocks, TRAIN 2021-01-01..2024-12-31, Angel One minute bars (split/bonus adjusted LIKELY, dividends unadjusted), costs COSTS_UNVERIFIED.
Stage-B portfolio after costs (n trades, net INR on 50,000, PF, max drawdown): gap1 n=1,603 +18,532 PF 1.08 DD 37.6% | gap2 n=813 +27,246 PF 1.19 DD 24.0% | gap3 n=443 +18,630 PF 1.26 DD 12.9% | open_extreme n=1,588 -39,446 PF 0.83 DD 97.2%.
2x costs: gap1 -52,512 | gap2 -13,155 | gap3 -3,035 | open_extreme -103,937. No-cost PF: gap1 1.46, gap2 1.57, gap3 1.68, open_extreme 1.14.
Report-only, NOT used to select: brokerage 0.03% of turnover instead of the assumed min(Rs 20, 0.1%): gap1 +45,716 PF 1.21 | gap2 +45,949 PF 1.35 | gap3 +30,481 PF 1.47 | open_extreme -26,145 PF 0.88.
Selection rule (>=300 trades, net>0, PF>=1.3, 2x-cost net>0): NO FINALIST. gap3 missed PF (1.26 < 1.3) and 2x-cost net (-3,035); gap1/gap2 missed PF and 2x-cost; open_extreme lost money. Per the pre-registration TEST stays untouched and S9/S10 are REJECTED.
Observation, not a result: the gap fade shows a pre-cost edge (stage-A no-cost PF 1.26-1.34) that the assumed cost model removes, and the result flips with the brokerage assumption. The cost model is the decisive unknown. Any follow-up must be a NEW pre-registration after the human verifies the broker's real charge sheet; it must not reuse these TRAIN numbers to pick a threshold.

### S9/S10 AMENDMENT 2 (2026-12-22, human instruction "use Angel One charges"; the broker is Angel One): COSTS NOW SOURCED
Cost model updated from Angel One's own pages (angelone.in/exchange-transaction-charges and its brokerage support page, read 2026-12-22): equity intraday brokerage = lower of Rs 20 or 0.1% per executed order, MINIMUM Rs 5 (the minimum was missing before); STT 0.025% on sell; NSE transaction charge 0.0030699% (was 0.00297%); stamp 0.003% on buy; SEBI Rs 10/crore; GST 18% on brokerage+exchange+SEBI; IPFT 0.0000001% ignored (negligible). A handout lists a 'Brokerage Plan - Custom' at Rs 20 or 0.03%; that is a negotiated plan, NOT assumed. COSTS_VERIFIED_FROM_PUBLIC_PAGES (not from the user's contract note; the user's actual plan is unconfirmed).
Why re-run: costs were flagged UNVERIFIED from the start and refreshing them from the broker's sheet was a pre-registered step. Strategy rules, grid {1,2,3}% and the selection rule are UNCHANGED. Disclosure: the analyst had already seen the report-only 0.03% sensitivity; the verified standard rate is HIGHER, so this cannot make the result look better than the assumed one except through the Rs 5 minimum and 0.0001% exchange change, both tiny.
The earlier TRAIN output (s9s10_train_20261222.txt) is kept as the first-cost-model run; the re-run goes to s9s10_train_angelone_20261222.txt. If no finalist again, S9/S10 stay REJECTED and TEST untouched.

### S9/S10 RESULT with Angel One standard charges (2026-12-22): STILL REJECTED on TRAIN; TEST untouched. Costs: COSTS_VERIFIED_FROM_PUBLIC_PAGES (Amendment 2). File: backtests/results/s9s10_train_angelone_20261222.txt
Stage-B after costs: gap1 n=1,602 +15,647 PF 1.07 DD 40.1% 2x -58,256 | gap2 n=813 +26,883 PF 1.19 DD 24.2% 2x -13,856 | gap3 n=443 +18,559 PF 1.26 DD 13.0% 2x -3,176 | open_extreme n=1,589 -45,264 PF 0.81 DD 106.3% 2x -115,606. No-cost PF: 1.46 / 1.57 / 1.68 / 1.14.
Selection rule: NO FINALIST (gap3 PF 1.26 < 1.3 and 2x-cost net < 0; gap1 and gap2 the same; open_extreme loses). The corrected costs moved every result by under 5%, so the earlier verdict stands. The report-only 0.03% 'Custom plan' figures (gap3 +30,020 PF 1.46) are NOT assumed because the user's plan is unconfirmed.

### COST DECISION (2026-12-22, human: "check the rules and go with the fixed value"): equity intraday brokerage is FIXED at Angel One's published STANDARD rate, lower of Rs 20 or 0.1% per executed order, minimum Rs 5 (config/costs.yaml), for all current and future studies until the human shows a contract note that says otherwise.
Why: Angel One's live pricing page and support page both state this rate. Angel One's account-opening handout (Ver 4.3, July 2026) lists plans named Premier, Value add and Custom, and in the passages read (the plan tables, about 4,000 of 193,000 characters) shows intraday as 'Rs 20 or 0.03%' for Premier and Value add; the plan that applies is whatever the client signed in the registration form, which we cannot see. The two sources conflict. The standard rate is also the higher cost, so it cannot flatter a result. The 0.03% case stays a report-only sensitivity. Any strategy that only works at 0.03% is NOT validated.

## S11 PRE-REGISTRATION (2026-12-22; human: "check both cost cases, keep checking the gap analysis, find the best strategy, check all edge cases, don't hallucinate"): GAP-FADE FAMILY, bounded search
Written BEFORE any S11 variant was run. Honest status: S9 TRAIN numbers (gap 1/2/3%) were already seen, so this is a SEARCH with disclosed forking paths, not a clean first test; protection comes from (a) a fixed, finite grid, all variants logged, (b) a strict selection rule that needs both cost cases, (c) the 2025-2026 TEST window being run ONCE, only for one finalist, and (d) a strict random-entry control. No guarantee of profit; REJECTED/INSUFFICIENT is a valid outcome and will be reported as such.
Cost cases (brokerage; everything else per config/costs.yaml, Angel One public rates): CASE A = lower of Rs 20 or 0.1% per order, min Rs 5 (standard plan, PRIMARY). CASE B = flat Rs 20 per order, no percentage cap (stress; always >= A). CASE C = lower of Rs 20 or 0.03% (Custom plan, REPORT-ONLY, never used to select or pass). A variant must satisfy every gate under BOTH A and B.
Grid (24 variants, all logged): gap threshold G in {2%, 3%} x side in {both, long-only (fade gap-downs), short-only (fade gap-ups)} x stop multiple m in {0.5, 1.0} (stop = entry -/+ m x |open - prev close|) x target fraction f in {1.0, 0.5} (target = open moved f of the way to prev close). Entry (09:21 bar open), exit (stop / target / close of 15:14), slippage 0.03%, sizing, stage-B portfolio rules, corporate-action guard: unchanged from S9. G=1% dropped (never close in S9).
TRAIN 2021-01-01..2024-12-31 selection: a variant is a FINALIST only if stage-B has >= 300 trades AND, under BOTH A and B: net > 0, PF >= 1.3, max drawdown <= 8% of 50,000 (the human's own risk rule); AND under 2x case-A costs net > 0; AND net after costs > 0 in at least 3 of the 4 TRAIN calendar years; AND the single best stock contributes < 40% of total gross profit. Several finalists => the highest case-B net. No finalist => S11 REJECTED, TEST untouched.
TEST 2025-01-01..2026-12-18, ONCE, only the finalist: gates under BOTH A and B: net > 0, PF >= 1.3, max drawdown <= 8%; 2x case-A net > 0; random-entry control p <= 0.05 (random entry time, same side, same stop distance, same exits; 1,000 draws). Any miss => REJECTED. A pass is only a candidate and still needs >= 20 forward paper trades (PROMPT section 7).
Edge-case report printed for the finalist (and a short table for every variant): net by TRAIN year, by side, top-3 stocks' share of profit, exit-reason counts, count of trades on days within 2 days after a >= 10% gap (news days), and the result excluding the largest 5 winning trades (outlier test).
Known unmodelled issues (disclosed, cannot be fixed with available data): dividends unadjusted (ex-date shows as a small gap), no earnings calendar, survivorship bias (today's NIFTY 100 members, 20 of 100 stocks by download-completion order), slippage 0.03% is a guess.

### COST COMPARISON (2026-12-22, human request: backtest with Rs 20 as the charge and with 0.1% as the charge, show the difference). No selection, no tuning; same trades, only brokerage differs. File: backtests/results/cost_compare_20261222.txt (src/research/cost_compare.py). 20 stocks; stage B on Rs 50,000 (fixed capital, no compounding).
Cases: FLAT20 = Rs 20 per order; PCT01 = 0.1% of order value, no Rs 20 cap (NOT how Angel One charges; stress only); STD = lower of Rs 20 or 0.1% (Angel One published). Net after costs, TRAIN 2021-2024 unless marked:
S8 ORB R=0.50%: FLAT20 -30,408 PF 0.57 | PCT01 -50,145 PF 0.41 | STD -28,475 PF 0.59 (gross -6,974). TEST 2025-26 (already spent, info only): -13,066 | -22,097 | -12,263 (gross -2,501).
S9 gap1%: FLAT20 -592 | PCT01 -25,518 | STD +15,647 (gross +89,655, 1,602 trades).
S9 gap2%: FLAT20 +22,009 PF 1.15 DD 27% | PCT01 +11,797 PF 1.08 DD 38% | STD +26,883 PF 1.19 DD 24% (gross +67,647, 813 trades).
S9 gap3%: FLAT20 +16,098 PF 1.22 DD 14% | PCT01 +15,130 PF 1.21 DD 13% | STD +18,559 PF 1.26 DD 13% (gross +40,294, 443 trades).
S10 open=low/high: FLAT20 -67,084 | PCT01 -111,723 | STD -45,264 (gross +25,052).
Reading: S8 and S10 lose under every case. Gap fade at 2% and 3% stays net positive under all three brokerage cases on TRAIN, but its profit factor (1.08-1.26) is below the 1.3 gate and its drawdown (13-38%) is above the 8% limit, so it is NOT validated. These S9 TRAIN numbers were already seen several times; they are not a clean test. TEST 2025-2026 remains untouched for S9/S10. The stopped S11 search (24 variants) is pre-registered and unrun.

### S11 RESULT (2026-12-22): NO FINALIST; S11 REJECTED on TRAIN; TEST 2025-2026 NOT touched. File: backtests/results/s11_train_20261222.txt. 24 variants, 20 stocks, TRAIN 2021-2024, cost case A (Rs 20 or 0.1%, min 5) and case B (flat Rs 20); case C (0.03%) report-only.
Selection rule (pre-registered): >=300 trades AND under BOTH A and B net>0, PF>=1.3, max drawdown<=8%; AND 2x-case-A net>0; AND profit in >=3 of 4 TRAIN years; AND top stock <40% of wins. Result: 0 of 24 pass. Every variant fails the 2x-cost test (best: G3_long_m0.5_f1.0 at -197) and the PF>=1.3 or drawdown test under case B.
Closest variants: G2_both_m0.5_f1.0 (the S9 2% fade): A +26,883 PF 1.19 DD 24.2%, B +22,009 PF 1.15 DD 26.7%, 2xA -13,856. G3_both_m0.5_f1.0 (the S9 3% fade): A +18,559 PF 1.26 DD 13.0%, B +16,098 PF 1.22 DD 13.5%, 2xA -3,176, profit in 3 of 4 years. G3_long_m0.5_f1.0: A +9,750 PF 1.30 DD 9.8% (208 trades, below the 300-trade floor), B +8,421, 2xA -197.
EDGE CASE FOUND: the 2% gap fade (the best-looking by net) earned its profit in ONE year: net by year 2021 +34,473, 2022 -5,302, 2023 -2,010, 2024 -278. Profit is also concentrated in the Adani group (top-3 stocks ADANIPOWER 27%, ADANIGREEN 20%, ADANIENSOL 18% of winning P&L) and on the short side (short +22,552 vs long +4,331). Excluding its 5 best trades the net is +17,658, so it is not just a few outliers, but it is a 2021 story. Variants with 3 positive years exist only at G=3% and are smaller and fail the cost-stress and drawdown rules.
Conclusion: the gap-fade profit seen in S9 is not stable across years and does not survive doubled costs. No result here is a basis for trading. S9/S10/S11 are closed unless new data or a new pre-registered idea arrives.

## S12 PRE-REGISTRATION (2026-12-22; human: "out of 63, pick top best 60 and do the back testing... what would be the long-term fix"). Written before any S12 run.
Universe: the 60 fully downloaded stocks with the MOST USABLE DAYS (data completeness only, never performance). data/ref/s12_universe_60.txt. About 40 were never tested: their results are reported separately as a cross-stock check.
Frozen strategies, TRAIN 2021-2024 only: S8 ORB R=0.50%; S9 gap 1/2/3%; S10 open=low/high; all 24 S11 gap-fade variants. Cost cases as S11 (A standard, B flat Rs 20; C 0.03% report-only).
Four candidate FIXES on the gap fade (stop 0.5x, target prev close, both sides), each at G=2% and 3% (8 variants, no others):
 F_MKT = trade only when the universe median opening gap has the same sign as the stock's gap and |median|>=0.5% (market-wide over-reaction).
 F_IDIO = trade only when |stock gap - median gap| >= G (stock-specific gap).
 F_TOP1 = only the single largest |gap| stock each day.
 F_CONFIRM = enter at the 09:30 bar, only if the 09:29 close has moved from the open back toward the previous close.
Finalist rule = S11's (>=300 trades; A and B net>0, PF>=1.3, max DD<=8%; 2x-cost net>0; >=3 of 4 years profitable; top stock <40% of wins). TEST 2025-2026 runs once, only for the finalist with the best case-B net, with the S11 gates incl. random-entry p<=0.05. No finalist = TEST untouched. 37 variants in total; a pass would still carry selection bias.

### S12 RESULT (2026-12-22): NO FINALIST of 37 variants; TEST 2025-2026 untouched. File: backtests/results/s12_train_20261222.txt. 60 stocks, TRAIN 2021-2024.
Case A net (Rs 50,000 start): S8 ORB -60,953 (gross -11,970, costs 48,983) | gap1 -23,673 | gap2 -1,141 | gap3 +10,759 PF 1.08 DD 31% | open=low/high -57,648. Best fix F_IDIO_G3 +17,060 PF 1.17 DD 13.5%, 2x-cost -12,410.
CROSS-STOCK CHECK FAILED: all 32 gap-fade variants lost money on the 40 stocks never tested before (gap2 -24,736 PF 0.82; gap3 -8,232 PF 0.88; best F_IDIO_G3 -74 PF 1.00). The S9/S11 profit was specific to the first 20 stocks (mostly Adani names) and 2021.

## S13 EVENT STUDY (2026-12-22; 2021-02..2023-12 only, 60 stocks, gross, no stops). File: backtests/results/s13_event_study_2021_2023.txt
Data upgrade first: gaps now use NSE's official raw open and previous close with exact ex-date dividends, bonuses and splits (PR bulletins). Angel's prices are only PARTLY adjusted (CANBK before 2022-05-10, HAL before 2021-09-24, NESTLEIND before 2021-12-31 are unadjusted for a later split); older runs dropped those jump days through the 20% guard.
About 60 cells were examined (all printed). Nearly every cell is within +/-10 bp, below the 19-34 bp round-trip cost. One coherent pattern: a stock that has moved >= 1.5 ATR14 from its adjusted previous close continues in that direction (entry 09:45 +31bp, 10:15 +35bp t=2.6, 11:15 +21bp; positive in all 3 years, in old and new stocks). With ~60 cells, t=2.6 alone is NOT significant; it needs independent confirmation.

## S13 PRE-REGISTRATION (written before any 2024+ number or any with-stop/with-cost run of this rule was seen)
Rule BIGMOVE: at the open of the 10:15 bar, z = (price / official adjusted previous close - 1) / ATR14 (mean of (high-low)/open over the previous 14 usable days). If |z| >= 1.5 trade in the direction of the move. No target; exit at the 15:14 close or stop. Excluded: split/bonus/rights/demerger ex-days without a clean official factor, ex-dividend days with no stated amount, stale previous day. If more signals than slots, larger |z| first.
Loss-reduction design: few, full-size trades instead of many small ones. Risk per trade <= Rs 500; qty = min(500/stop distance, cash/slots); orders below Rs 15,000 are skipped (brokerage too large a share).
Variants (4, no others): stop {0.5, 1.0} x ATR14, slots {1, 2}. Selection on 2021-2023: best case-A net after costs. Then ONE look at 2024 for that variant. Continue only if 2024 case-A net > 0. Then ONE look at TEST 2025-01-01..2026-12-18, and at the stocks never used in any run ("fresh": finished stocks outside the 60 and later downloads), all years.
Final gates (TEST): case A and case B net > 0, PF >= 1.3, max DD <= 8%, 2x-cost net > 0, random-entry p <= 0.05 (same stock, day, side and stop size, random entry 09:35-14:40, 1,000 draws). Even a PASS only earns >= 20 forward paper trades. Report-only: notional up to 2x cash (intraday margin about 40% of capital, inside the 50% rule), 0.03% brokerage, slippage 0.10%.

### S13 TRAIN 2021-2023 + AMENDMENT 1 (before 2024 was opened). File: backtests/results/s13_train_20261222.txt
Case A net: s0.5_k1 +19,970 PF 1.25 DD 11.3% (n=340) | s0.5_k2 +7,834 | s1.0_k1 +1,814 | s1.0_k2 -4,387. SELECTED s0.5_k1. Weak points: 2x-cost net -1,078; slippage 0.10% leaves +3,050; net without the 5 best trades +6,788.
Amendment 1: the registered random-entry-time control is INVALID for this rule: entries drawn before 10:15 already use the direction known only at 10:15 (hindsight; average random net +14,629, p=0.233). Replaced by a coin-flip DIRECTION at the same minute, same stock-days and stops; gate p <= 0.05 unchanged.

### S13 RESULT (2026-12-22): REJECTED. TEST 2025-2026 is now SPENT for this rule. Files: s13_2024_20261222.txt, s13_test_20261222.txt, s13_fresh_20261222.txt
2024 (one look): case A +1,664 PF 1.05 DD 13% (n=131), continued per the written rule. TEST (one look): case A -12,463 PF 0.80 DD 30.8% (n=262; gross only +3,929 vs costs 16,392), B -12,464, 2x -28,855, coin-flip p=0.066. All gates fail.
Fresh stocks (6 only, incl. 4 with short histories): +8,199 PF 1.70, n=52, but PNB alone is +6,269 and net without the 5 best trades is -4,666: too few trades, not evidence. No re-tuning on the spent window.
Decay of gross edge per trade: 2021-23 Rs 121, 2024 Rs 74, 2025-26 Rs 15, against a cost of Rs 61-63 per trade.
### ORDER-SIZE DIAGNOSTIC (TRAIN, 60 stocks; order_size_cost_20261222.txt): costs take 86-120 bp on orders under Rs 5,000, 27 bp at 5-15k, 22-24 bp at 15-30k, 13-16 bp at 30-50k. Gap 2%: the 355 orders under Rs 15,000 lost 8,244 net. ORB: 253 such orders lost 3,616. Rule adopted for future backtests: no order under Rs 15,000. It reduces losses; it does not create an edge.

### DATA CORRECTION (2026-12-22): SBIN was packed with one failed window (2021-12-31..2022-01-27, 19 trading days missing)
Cause: consolidate_stock.py counted 78 good windows, and SBIN had 2 extra off-grid test windows. Fixed: all 78 exact grid windows must be OK/EMPTY. SBIN was the only packed stock affected. Effect: only the S13 "fresh" check used SBIN (it is not in the 60 stocks), so S12 and the S13 train/2024/test results are unchanged. The fresh check was already "not evidence"; its verdict does not change.

## S14 PRE-REGISTRATION: multi-day holding, delivery, long only (2026-12-22, written before any S14 number was seen)
Data: NSE daily bulletins 2016-01-01..2026-12-18 (raw OHLC, traded value, ex-dates), official symbol-change list. Point-in-time universe: on each day the 100 EQ stocks with the highest median traded value over the previous 60 sessions (>= 252 sessions of history, close Rs 20 to 8,000, ETFs/funds excluded). This removes the survivorship bias of the current NIFTY 100 list.
Execution: signal at the close, buy at the next open, slippage 0.10% per side. Costs: Angel One delivery (brokerage lower of Rs 20 or 0.1%, min 5; STT 0.1% both sides; NSE 0.0030699%; stamp 0.015% buy; SEBI; GST 18%; DP Rs 20+GST per sell). Dividends credited on the ex-date, splits/bonuses applied with official factors; a position is sold at the close before any rights/demerger/scheme ex-date.
Risk rules: at most 3 positions, at most 50% of Rs 50,000 invested (slot Rs 8,333), stop on every position 6% below entry (risk <= Rs 500), fill at the stop or at the open if it gaps below. Fixed capital, no compounding.
Variants (14): MOM: monthly (21 sessions) top 3 by return over L in {126, 252} sessions skipping the last 5, kept while still in the top 20. BRK: close at a new 55-day high with traded value >= 1.5x its 60-day median, trailing stop 3 x ATR14 from the highest close, max 60 sessions. REV: RSI(2) < 10 and close > 200-day average, exit when close > 5-day average or after 10 sessions. PULL: 5-day return minus market <= -7% and close > 200-day average, hold 5. DRIFT: day return minus market >= +5% with traded value >= 3x median, hold H in {10, 40}. Each with market filter F in {0, 1} (1 = Nifty 50 close > its 200-day average). Priority when slots are short: MOM by return, BRK/DRIFT by value ratio, REV/PULL by lowest RSI / largest fall.
Windows: TRAIN 2017-2021; CONFIRM 2022-2024; TEST 2025-01-01..2026-12-18 (one look, at most 2 variants). TRAIN gate: net > 0, PF >= 1.3, 2x-cost net > 0, random-stock control p <= 0.05 (same entry days, slots and holding lengths, random stock from the same universe: separates stock picking from a rising market). At most 3 go to CONFIRM; needs net > 0, PF >= 1.2, control p <= 0.10. TEST gates: net > 0, PF >= 1.3, DD <= 8%, 2x-cost net > 0, p <= 0.05. Benchmark shown next to every result: Nifty 50 price change on the same Rs 25,000.

## S15 PRE-REGISTRATION: every frozen intraday rule on the complete 100-stock data (2026-12-22, before any of these numbers were seen)
No new rule and no new parameter. The 37 S12 variants (S8 ORB, gap fades, open=low/high, S11, four fixes) run unchanged on (a) the 40 stocks outside the S12 set and (b) all 100, 2021-2024, case A and B costs. S13 BIGMOVE s0.5_k1 runs unchanged on the same 40 stocks, all years. (Six of the 40 were already seen once for S13 only.)
Decision: a rule counts as "works" only if it passes the S11 finalist rule on BOTH (a) and (b); only then may it use the untouched 2025-2026 window. Expected by chance with 37 variants: about 1 to 2 looking good on one set alone, so passing only one set is not evidence. If none passes: large-cap cash intraday is closed as a research line for this capital, and no further intraday variants are tried on 2021-2026 data.

### S14 DATA NOTE + TRAIN RESULT (2026-12-22). File: backtests/results/s14_train_20261222.txt
264,993 stock-days in the point-in-time top 100, 2016-2026; 20 opening moves > 15% remain after adjustment, all demergers/schemes (flagged and avoided) or real moves (Paytm 2024, 23-Mar-2020, 7-Apr-2025). Bulletin purpose wording extended (BON/SPLIT forms); moved ex-dates resolved by the exchange's own prices. SHRIRAMFIN 5:1 (2025-01-10) is absent from the bulletins; evidence: NSE close 2809.85 -> open 566.00 while Angel's adjusted series is continuous (565.79 -> 565.00).
TRAIN 2017-2021: 3 of 14 pass: MOM126_F0 +17,234 PF 1.46 p=0.018; MOM252_F0 +27,802 PF 1.89 p=0.009; MOM252_F1 +24,058 PF 1.90 p=0.006. BRK, REV, PULL lose; DRIFT10 has selection skill (p 0.001-0.005) but costs eat it. These 3 go to CONFIRM 2022-2024.

### S14 CONFIRM and TEST as first run (2026-12-22), and a universe bug
CONFIRM 2022-2024: MOM126_F0 +14,902 PF 1.65 p=0.060 PASS; MOM252_F0 +4,834 p=0.496 fail; MOM252_F1 -3,902 fail. TEST 2025-2026 (one look, MOM126_F0): -10,345 PF 0.46 DD 25.9% p=0.954 FAIL.
BUG found afterwards: three silver ETFs (HDFCSILVER, SILVERIETF, TATSILV) passed the fund filter although the registered universe excludes funds. Fixed with NSE's official ETF lists. All stages are re-run on the corrected universe with unchanged rules and gates; both sets of numbers stay in this log, and a corrected test cannot count as a fresh look.
Report-only diagnostic (not used to choose anything): the result depends strongly on which day the monthly schedule starts, so single-schedule numbers are noisy.

### S15 RESULT (2026-12-22): intraday on the complete 100 stocks. 0 of 37 pass on either set; TEST 2025-2026 untouched for S9-S12
40 stocks outside the S12 set, case A net: ORB -35,608; gap 1/2/3% -77,276 / -53,130 / -25,674 (gross itself is about zero or negative); open=low/high -87,791; all 24 S11 and all 8 fix variants negative (best -2,924). All 100: best is F_IDIO_G3 +7,864 PF 1.05, still carried by the original 20 stocks. BIGMOVE on the 40 stocks, all years: -13,880 PF 0.89 (n=486); the earlier +8,199 on 6 stocks was luck, as warned. DECISION per pre-registration: large-cap cash intraday is CLOSED for this capital; no more variants on 2021-2026 data.

### S14 FINAL (corrected universe; unchanged rules). Files: s14_*_v2_20261222.txt, s14_schedules_20261222.txt
TRAIN and CONFIRM unchanged (MOM126_F0 +17,234 and +14,902). TEST corrected: -13,942 PF 0.29 DD 33.1% p=0.998 (first run -10,345). Status: FAILED its registered test, REJECTED for promotion.
Report-only, all 21 monthly start days, MOM126_F0: mean net +25,429 / +16,086 / +2,778 (train / confirm / test), profitable 21/21, 21/21, 14/21; random stocks on the same days +4,158 / +3,072 / -3,830. The registered start day was the worst of the 21 in the test window. MOM252_F0: +21,372 / +17,714 / +16,753 (its test window was NOT earned through the gates, so this is a hint, not proof). Mean drawdown 11-26%, far above the 8% limit; about 1 trade in 4 wins; the profit comes from a few big winners. Nifty 50 on the same Rs 25,000: +28,041 / +8,537 / +2,091 = 38,669 before dividends versus 44,293 for MOM126, so the advantage over an index fund is small.
Lesson: single monthly schedules are too noisy to judge; a future momentum test must spread the 3 slots over different weeks, and only NEW data (forward paper trades) can now confirm it.

### S16 PRE-REGISTRATION (2026-12-22, written before any 2010-2015 price was opened by any strategy code)
Correction first: every S14 drawdown so far counted CLOSED trades only. Marked to market daily, MOM126_F0 averages 30.3% / 21.2% / 20.5% (train/confirm/test), not 25.9 / 17.7 / 19.2. S16 uses daily marks only.
DESIGN window = 2017-01..2026-12 (already seen, proves nothing). UNSEEN window = 2011-01-03..2015-12-31 from official NSE bulletins (2010 = warm-up). It is opened ONCE, for all variants below, no re-tuning afterwards. Data-parsing fixes found by the panel check are allowed and disclosed; rule changes are not.
STOCKS (S14 universe, costs, Rs 8,333 slots, Rs 500 risk): three sleeves of one stock each, rebalanced on different weeks (days 0, 7, 14 of a 21-session cycle); keep while in the top 20, else replace with the best-ranked unheld of the top 6; a stopped sleeve waits for its next date. Signals (must be > 0): M126, M252, R126 (126-day momentum divided by daily volatility). Stop 6% (Rs 8,333) or 10% (size falls to Rs 5,000 to keep risk at Rs 500). 6 variants, every result averaged over 21 start days.
ETF (Rs 25,000 total, stock-level costs charged, cash earns 0, trade at next close, monthly check): TREND = half NIFTYBEES half GOLDBEES, each held only above its 200-day average; DUAL = the one of NIFTYBEES/JUNIORBEES/GOLDBEES with the best 252-day return if positive, else cash. Benchmark: static half NIFTYBEES half GOLDBEES. ETFs have no per-trade stop-loss, which breaks the project's SL rule, so any ETF use is a HUMAN decision.
PRIMARY: one stock variant and one ETF variant, chosen on DESIGN by mean net / mean daily drawdown.
PASS on UNSEEN (primary only): mean net > 0; mean PF >= 1.3 (stocks); net > 0 at double costs; real beats random stocks in >= 17/21 start days (stocks); mean daily drawdown <= 15%. A pass earns forward PAPER consideration only; the 8% project drawdown limit still needs a human decision.
S16 DATA NOTE (before opening UNSEEN): 1,483 bulletins 2010-2015; 8 special Saturday sessions are absent. The panel check found three wrong corporate actions, confirmed in the exchange records and prices, and fixed: TECHM 2015-03-19 (bonus 1:1 + split 10 to 5), INFY 2015-06-15 (bonus 1:1, ratio cut off in the record), ADANIENT 2015-06-03 (demerger). No rule changed. DESIGN result: primary stock variant = R126_06 (net/drawdown 2648), primary ETF variant = TREND (2965).

### S16 RESULT (2026-12-22). UNSEEN 2011-2015 opened once; files s16_*_20261222.txt, audit_s14_20261222.txt
STOCK primary R126_06: mean +5,862, PF 1.22 (needs 1.3), beats random 18/21, daily drawdown 19.7% (needs <= 15%): FAIL.
ETF primary TREND: +3,969, positive 21/21, 2x cost +3,061, drawdown 6.9%: PASS as registered, but it earned LESS than the index (+7,262) and than static half/half (+6,559), so it lowers risk, it does not add profit.
Other five stock variants (reported, not selectable as proof): all positive; M126_10 +10,967 PF 1.46 drawdown 14.7%, 21/21 up, beats random 21/21; M126_06 +13,778 PF 1.35 but 21.9%; M252_06 +4,825; M252_10 +7,551; R126_10 +6,267. DUAL ETF +26,075 rests on 6 switches in 5 years; in DESIGN it lagged static half/half (33,078 vs 66,074).
Consistent across both windows: (a) all 6 variants positive on average and above random stocks; (b) the 10% stop with smaller size lowers daily drawdown in 6/6 comparisons; (c) all trades outside the best 5 lose money in total. NOT consistent: Nifty 200-day filter and avoiding volatile stocks (help 2011-2015, hurt 2017-2026), so neither is added.
Exploratory: more slots or capital up to Rs 5 lakh does not bring drawdown under 8% (13.8-38.5%); larger orders cut costs from about 2.1% to 1.2% of capital a year at 5 slots.
Audit: rankings recomputed independently 10/10 identical; 2 of 197 trades touched a one-price day; drawdowns previously reported were closed-trade only and are corrected above.
STATUS: nothing promoted. Best forward PAPER candidate = M126_10 (chosen with hindsight, so only new data counts). The UNSEEN window is now SPENT.

### DIAGNOSIS (2026-12-22, requested by the user; no rule changed, no unopened window used). Files: diag_{intraday,delivery,fno}_20261222.txt
Live and paper trades: 0 (journal/trades.csv is empty), so everything here is backtest. GROSS = raw market prices before slippage; earlier logs called a figure "gross" that already had slippage taken out.
CORRECTION: S15 said intraday gross was about zero or negative on the last 40 stocks. That was after slippage. Before slippage it is positive but small (gap fades 5-8 bp per trade on those 40, not distinguishable from zero) against 27-30 bp of costs.
Intraday portfolio, 100 stocks 2021-24, gross / net: ORB +18,537 / -58,858; gap 1% +98,647 / -37,546; gap 2% +83,873 / -23,248; gap 3% +64,468 / +1,695; open=low/high +53,818 / -58,848. Big move 2021-26: 60 stocks +73,054 / +9,171; other 40 +27,758 / -13,880. All 32 other variants gross > 0, 5 net > 0. The gap-fade gross sits mostly in the first 20 stocks and in 2021.
Stops, intraday: held to the planned exit, 8-19% of stopped trades end as winners; the target is reached later in 5-15% of gap-fade stops; total P&L with or without the stop differs by less than 2 standard errors in all 8 main rows. Intraday stops are not the cause of the loss.
Stops, momentum: 6% stop: 31-43% of stopped trades would have ended as winners and 70-86% came back to entry; holding was better in 21/21 schedules in both windows (M126). 10% stop: 21-39%. Limits: schedules overlap, the replay ignores that a stopped slot is reused, and without a stop the worst single loss was -67% to -85%.
Options: slippage (assumed 5% / 10% of premium, not measured) is larger than gross in 2026 and on all-stock spreads. S2 re-run gives 59 trades (39 on 12-18) because bulletin files were added since; net unchanged in substance (-80,584 vs -81,306).

### STRESS TEST of momentum M126, 3 stocks, 10% stop (2026-12-22, requested by the user). Already-seen data, nothing selected. Files: stress_*_20261222.txt
2022-01..2026-12-18 on Rs 50,000, average of 21 start days, daily marks, all costs: +17,358 (12,492 to 23,952). By year: 2022 -895, 2023 +9,437, 2024 +2,368, 2025 -2,581, 2026 +9,029: two years make the profit; without the best year +6,899. Without the best 3 trades -1,440. Random stocks +1,149. Nifty on the same Rs 15,000 +7,239.
Max drawdown: average Rs 13,236 (19.3%), worst Rs 15,564 (22.6%), 2024-07-11 to 2026-02-17; Nifty on Rs 15,000: Rs 3,518. Above the 8% limit. Profit per rupee of drawdown was worse than Nifty in 2022-26, about equal in 2017-21, better in 2011-15.
Shakes: one week later changes the result by Rs 3,540 on average (2022-26); every one of 17 single changes stays positive on average in all three periods. Top 5 with the same total money: +8,581 / +13,253 / +6,026 versus +17,358 / +19,280 / +10,967 for top 3; the scale check is in stress_scale. Verdict: not pure luck, but lumpy, few-winner dependent and too deep a drawdown to promote. Status stays NOT_VALIDATED.
Scale check: with 10x the money top 5 earns 12,441 / 19,474 / 10,446 per Rs 50,000 against 18,086 / 22,635 / 13,637 for top 3, so in 2022-26 roughly a third of the top-5 shortfall is small-account friction (charges, shares dearer than one slot) and the rest is weaker 4th and 5th picks.

### AUDIT of momentum M126, 3 stocks, 10% stop (2026-12-22, requested by the user). No rule changed, no new strategy trial. Files: audit_fills_*, audit_top3_*
1 Entry: decided after the close, bought at the next day's open; 0 of 4,403 trades earlier than that. 2 Stops: 247 of 2,710 stops opened below the stop and all were filled at the real open. If every other stop had filled at the day's low the result is about Rs 4,400-4,500 lower per window.
3 Corporate actions: every jump behind the picks was listed. Nine split/bonus records had wording the reader missed (all outside the top 100 on the day; only CONCOR 2018 after 2015); correcting them changes no result. Added to OVERRIDE, effective at the next panel rebuild.
4 Circuits: NOT modelled until now. If a stock closing at a circuit band cannot be traded that day: 15,862 / 18,712 / 10,234 (2022-26 / 2017-21 / 2011-15) instead of 17,358 / 19,280 / 10,967. Worst single trade -79% (ATGL, 22 sessions stuck, 2023) and -89% (GITANJALI, 2013), so the Rs 500 risk cap does not hold in a lower-circuit lock. The strict figures are the reference from here on.
Best-3 trades, all 21 start days: 22 distinct trades in 6 stocks (PFC, CUPID, BSE, IRFC, ADANIPOWER, ATHERENERG). All agree with the raw NSE files, none locked on the buy or sell day; bonuses PFC 1:4, CUPID 4:1, BSE 2:1 adjusted and confirmed from exchange or company documents. CUPID and ATHERENERG were still open on 2026-12-18: on average Rs 7,833 of the 17,358 is unsold profit.
The 10% stop was picked after seeing results; the pre-chosen 6% version (R126_06) failed its test.

## S17: frozen momentum plus Nifty 200-day filter (idea and pass rule from the user; numbers fixed 2026-12-23 IST BEFORE the run)
Rule, one version only: M126_10 with strict circuits, plus: if the Nifty 50 closes below the average of its last 200 closes, all stocks are sold at the next open and nothing is chosen until it closes above again; each sleeve then waits for its own next decision day. All costs. 21 start days.
Older period = 2011-2015 and 2017-2021 (2016 is warm-up data). PASS needs BOTH: (1) "cut the drawdown a lot" = the average maximum drop in rupees over the older period falls by at least HALF (about what is needed to come near the 8% limit); (2) "beat the Nifty" = average profit of the two windows added together is above the Nifty on the same Rs 15,000 (price only). 2022-2026 is report-only: it gave the idea. If either fails, the filter is dropped. No second version.
Not untouched data: an entry-only Nifty filter was already tried on the older S14 version (2017-2021: +6,256 with, +17,234 without), and S16 split its trades by the filter (helped 2011-2015, hurt 2017-2026). The sell-everything version and its drawdown were never measured.

### S17 RESULT (2026-12-23 IST): FAIL on both parts, filter DROPPED. File s17_20261223.txt
Older period: average drop 8,591 -> 7,769 (-10%, needed -50%); profit with filter 20,147 against the Nifty's 21,231 (28,946 without the filter). It cut profit in all three windows; in 2022-2026 profit 15,862 -> 7,194 and the drop grew, 13,225 -> 13,758. Reason seen: 36 to 53 switches per window, sold low and bought back late.

### Before the paper trial (2026-12-23 IST): kill line and size. File kill_line_20261222.txt
Strict circuits, 63 runs: none reached 25% (worst 22.5%); all 63 broke 8% at some point, after a median of 181 sessions. 38% of 6-month periods lost money; the largest fall inside any 6 months was Rs 11,679, so the 25% line (about Rs 12,500) cannot be expected to fire in the first months.
Size: Rs 1,500 per stock keeps the drop near 8% (worst 7.9 / 8.3 / 7.9%) but earns 4,519 / 2,848 / 390 per window, because charges are fixed per order. Report only.
Paper job `src/research/paper_m126.py`: replayed evening by evening on 2026 data from three start days (218, 193 and 168 evenings): no rewritten row, every buy and sell equal to the backtest. Rules in strategies/M126_10_RULES.md, locked, NOT started.

### Locked M126_10 rules, one unbroken run 2011-2021 (2026-12-23 IST, requested by the user). File old_decade_20261223.txt
NOT untouched data: 2011-2015 was opened for S16 (six versions), 2017-2021 was the training window that picked momentum. Only 2016 had never been traded (warm-up data).
+29,037 on average (23,436 to 35,958; 21/21 up). Nifty on Rs 15,000: +27,434 on price, +33,533 with dividends (NSE Nifty 50 TRI calendar-year returns, from published tables). Drop: average Rs 9,577 (15.6%), worst 10,263 (18.2%); Nifty on Rs 15,000: 11,620. Without the best 3 trades -857. 2016: -1,283, 6/21 up.

## S18: watch-list exclusion (user's rule; written 2026-12-23 IST BEFORE the run)
One version: on a decision day, a stock is not eligible (not bought, and not kept) if NSE's own lists dated that day show it in GSM, long-term ASM or short-term ASM at any stage, or with a 2%, 5% or 10% circuit band. A 20% band or no band is allowed. Lists as published on each day, never today's list applied backwards; if a day has no file, the latest earlier one.
Data limits: band lists exist from 2019-12-30, ASM/GSM lists only from December 2024. So the full rule can be seen only on 2025-2026. That is too little to prove anything.
This is a SAFETY rule chosen by the user before seeing its effect. It is not accepted or rejected on profit; the run only shows what it costs. Known before the run: CUPID was in long-term ASM stage 1 at the July 2026 purchase, so its profit will probably disappear.

### S18 RESULT (2026-12-23 IST). File s18_20261223.txt. The rule is kept as decided in advance: a safety rule, not a profit rule
2022-2026: +14,000 with the lists against +15,862 without; average drop 10,217 against 13,225; worst drop 25.4% (3 of 21 runs just past 25%) against 22.5%. Without the best 3 trades -2,897. NIFTYBEES on Rs 15,000 over the same time +8,229.
2025-2026, the only stretch with ASM/GSM lists: +3,919 against +7,290. CUPID goes (-6,858 a run); only 1 to 4 of the 100 stocks are excluded on an average day.
It does NOT prevent the worst trade: ATGL (one share bought 2022-07-29) still had a 20% band when the crash began and lost Rs 2,428 (79%). An earlier chat message said about Rs 3,900: wrong.

### PAPER TRIAL M126_10 with watch lists: started by the human's go-ahead, 2026-12-23 IST
Rules, kill rule (25%) and bar (beat NIFTYBEES with dividends after all costs) in strategies/M126_10_RULES.md, committed before the first decision. First decision after the close of 2026-12-23. Expected from the backtest: BELOW the bar over 2011-2021. Purpose: test the rules on new data and the daily machinery. No money.

## S19: gap fade on big gaps, volatile stocks, strong opening volume (idea, lockbox and pass rule from the user; written 2026-12-23 IST BEFORE any S19 number was seen)
Why: the 1% gap fade made 19.9 bp a trade after slippage-free fills against 27.4 bp of costs (2021-2024), so each trade must earn more. S15 closed large-cap intraday "no more variants on 2021-2026 data"; the user reopens it for this one idea. That is logged, not hidden.
LOCKBOX: minute data 2025-06-19..2026-12-18 (18 months) is sealed (strategies/S19_LOCKBOX.json). Building reads only a copy that ends 2025-06-18. How clean is it: no gap-fade version has ever been run after 2024-12-31. But this window was already used by other rules (ORB on 20 stocks, BIGMOVE on 100 stocks, momentum on daily prices), so it is unseen for the gap fade, not virgin.
Trade (unchanged from S9): against the opening gap, entry at the 09:21 open, stop 0.5 x gap, target the previous close, flat at the 15:14 close. Official gap (dividends, splits). Risk Rs 500, at most 3 positions, cash only, biggest gap first, no order under Rs 15,000, daily halts. Kept out: ASM/GSM and 2/5/10% bands by the last NSE list before the day (user's standing rule). Costs: Angel One standard charges on both legs plus slippage 0.03% a side.
Filters, all known before entry: gap >= 2, 3 or 4%; 14-day average range in the top half or top quarter of the 100 stocks that day; first-5-minute volume >= 2x or 4x its own 14-day average. 3 x 2 x 2 = 12 versions, no others. 9 reference rows with filters off are printed and cannot be chosen.
Choice on 2021-01..2025-06-18: at least 100 trades, net > 0 after all costs, AND net > 0 without 2021 (known: the old gap-fade profit was 2021 only). Highest net among those is frozen and committed. If none qualifies: DROPPED, and the box stays sealed for the next idea.
PASS RULE (user): one run on the locked window; net > 0 after all costs, or it is dropped. No second look, no re-tuning. Doubled charges, 0.10% slippage and random signs are printed for information only.

### S19 BUILD RESULT on 2021-01..2025-06-18 (2026-12-23 IST; file s19_build_20261223.txt) and what a pass could mean, written BEFORE the box was opened
11 of 12 versions fail the opening rule. One qualifies: G4_R50_V4 (gap >= 4%, range in the top half, volume >= 4x): 130 trades, before charges +6,927 (26.4 bp after slippage), charges 6,702, NET +225, PF 1.01, +1,117 without 2021. t = 0.04, i.e. indistinguishable from zero; best of 12; charges doubled -6,477; slippage 0.10% -3,792; without the 5 best trades -6,068. It is frozen and the box is opened because the written rule says so.
About 44 trades are expected in the locked window. Chance of a net profit there by luck: 25% if there is no edge before charges, 50% if the edge exactly pays the charges. So a FAIL drops it, and a PASS would be weak evidence: at most forward paper, never real money.
FINDING (file s19_trace_20261223.txt, src/research/s19_trace.py): the old gap fade's "juice" sat in stocks that must be kept out. Plain 2% gap, 2021-2024, after slippage: 71,674 with every stock; 59,364 of that from stocks on NSE's 2/5/10% band list (ADANIPOWER, ADANIENSOL, ADANIGREEN lead); 6,263 (2.0 bp a trade) without them, against charges of 63,424.

### S19 RESULT (2026-12-23 IST): FAIL, DROPPED. The box was opened once; file s19_locked_test.txt
Locked window 2025-06-19..2026-12-18, G4_R50_V4: 42 trades, before charges (after slippage) -245 (-2.9 bp), charges 2,146, NET -2,391, PF 0.73, win 38%, drawdown 5.1%. 2025 -1,500, 2026 -891; longs and shorts both lose. The edge before charges was gone, so cheaper costs would not have saved it.
The locked window is now spent for the gap fade. No re-tuning, no second look. Large-cap cash intraday is closed again.

## S20: buy the dip in strong stocks (idea, stock split and pass rule from the user; written 2026-12-23 IST BEFORE any S20 number was seen)
KNOWN BEFORE THE RUN: a near copy already failed. S14 REV (RSI(2) < 10 above the 200-day average, sold above the 5-day average or after 10 sessions), 2017-2021, all stocks: 941 trades, 28 bp a trade before any cost against 96 bp of costs, net -49,744. PULL (fell 7% against the market in 5 days, held 5) lost 34,360. No dip rule has been run on 2011-2016 or after 2021.
SPLIT (user): by stock, not by time. Every stock that was ever in the daily top 100 by traded value in 2011-2026 is put in half A or half B by a random draw with seed 20261223 (strategies/S20_SPLIT.json; separate files). Build on A over the full period, ONE test on B over the full period. Limits: same market and same years, so it catches rules that fit a few lucky names, not rules that fit these years; and half B was inside the 2017-2021 S14 run above. The final exam is forward paper.
Trade: at the close, the last 3 (or 4) sessions all closed lower and the close is above the 200-day average; buy at the next open, deepest fall first. Sell at the open after the first close that counts as a bounce, or after the 10th session. Bounce = first higher close (up), or first close above the 5-day average (ma5). Smallest total fall 0% or 5%. 2 x 2 x 2 = 8 versions, no others.
Unchanged from S14: at most 3 positions, Rs 8,333 each, 6% stop on every position (Rs 500 risk; a gap fills at the open), slippage 0.10% a side, Angel One delivery charges, fixed capital, dividends credited, sold before a demerger or rights ex-date; such ex-dates never count as a falling day. Strict circuit rule of M126_10. Kept out by the NSE list of the decision day: GSM, ASM, 2/5/10% bands (bands exist from 2019-12-30, ASM/GSM from Dec 2024; earlier years cannot be filtered).
PASS RULE (user), used for both halves: net > 0 after all costs AND the average trade makes at least 2x its cost. Read as: profit before any cost >= 2 x (charges + slippage). Build half: also at least 100 trades; the highest net among passing versions is frozen and committed, then half B is opened once with the same pass rule. If no version passes on A: DROPPED and half B stays closed.

### S20 RESULT (2026-12-23 IST): FAIL on half A, DROPPED. Half B was NOT opened. File s20_build_20261223.txt
0 of 8 versions pass; all lose. Before any cost every version earns 0.23% to 0.53% a trade; all costs are 0.96%, so 0.24x to 0.55x of cost against the 2x required. Least bad D4_F5_ma5: 1,176 trades, +48,309 before cost, 88,735 of costs, NET -40,426; positive in 3 of 16 years. Closest to its cost D4_F5_up: 0.53%, 0.55x, NET -46,932.
The bounce is real but small: after a 4-day fall of 5% or more, stocks beat other uptrend stocks by 0.21% on the next day (t 3.7) and 0.35% over 3 days (t 2.1). It beats random stocks on the same days (-40,426 against -100,618) and still cannot pay for delivery trading. At Rs 1 lakh a trade the cost is about 0.5%, so a bigger account would only reach about break-even, not 2x.
Engine check: reproduces the S14 dip run trade for trade (941 trades, -49,744). Half B stays sealed; it was never read for this rule.

## S21: weekly NIFTY spreads with a worst loss fixed before entry (idea and demands from the user; written 2026-12-23 IST BEFORE any S21 number was seen)
CORRECTION to the premise: the old spread (S1/S5) that won 88% in 2026 ALREADY had a wing 100 points below, so its loss was capped (worst -6,422 a lot). It failed because the credit was too small for that cap: average win 318, average loss 5,040, so it needed 94% wins. A wing alone cannot fix that; more credit per rupee at risk might. Hence closer strikes and a two-sided version (put spread + call spread = iron condor: two credits, but only one side can lose).
DATA: official NSE F&O closes from 2019-02-11 (first weekly NIFTY options) to 2026-12-18. 2019-02 to 2024-11-20 was never seen by any option test here and contains March 2020 and 4 June 2024. 2024-11-21 on was seen by S1, S5, S7. End-of-day closes only: no bid/ask, no intraday path.
RULE: sell at the close of the first session after a weekly expiry, for the next expiry; hold to expiry, settle at the Nifty close. Short strike = first listed strike at least 1, 1.5 or 2% away; wing 0.4% or 0.8% of Nifty further out (rounded to 50 points); all legs must have traded that day. Put spread only, or both sides. 2 x 3 x 2 = 12 versions, no others. No stop: S1 and S7 showed that end-of-day stops made it worse; the wing is the stop. Weeks that cannot be priced are counted, not guessed.
MONEY: one lot at today's size (old prices scaled by Nifty now / Nifty then, lot 65), slippage 5% of each premium (at least Rs 0.10), Rs 20 an order, today's STT 0.15% (also on the exercised wing), exchange, stamp, SEBI, GST. The cap (width - credit + entry charges) is known before entry; only the STT on an exercised wing can add to it.
PASS RULE: after all costs, net > 0 (a) over all years, (b) over the never-seen 2019-Nov 2024 and (c) since then, both separately; (d) still > 0 with slippage doubled; (e) no loss beyond the cap plus that STT. The ugly weeks (March 2020, June 2024 and others) are inside the test and printed one by one. Highest net among passing versions goes to forward PAPER, nothing more: it is the best of 12 on data used to choose it. If none passes: DROPPED.
Reported next to it, not a gate: the account needed so that the worst loss is 1% of capital.

### S21 RESULT (2026-12-23; s21_run_, s21_checks_, s21_ugly_20261223.txt): NONE of 12 passes. DROPPED, no paper trial.
Engine check first: reproduces the old spread of 2026 exactly (49 trades, 88% wins, -16,569). Data: 1,943 sessions, one file missing at NSE (2021-03-30), 408 weekly expiries.
- Net after costs, all years, one lot: every version negative, from -37,857 (put spread, 2% away, 0.8% wing; 92% wins, needs about 94%) to -407,617. All 12 negative on the never-seen 2019-Nov 2024. Put spread closest to the old one (put_20_4): 401 trades, 90% wins, needs about 95%, average win 260, average loss 4,476, net -80,546.
- Cap: held in every trade (only the STT on the exercised wing came on top, at most a few hundred rupees). Worst loss, one lot: put_20_4 -8,364, put_20_8 -16,198, two-sided 20_8 -15,483. For that to be 1% of capital: about 8.4 lakh and 16.2 lakh. At Rs 50,000 it is 17% and 32%.
- March 2020: put_20_8 lost the full cap two weeks running (-13,425 and -16,198). June 2024: Nifty -5.9% on 4 June, back above the strikes by the expiry on 6 June, so it won; at the 4 June close the clean-price position was at -5,409.
- DATA CORRECTION: the +9,855 election week printed for put_20_8 is false, from a stale close (21850 PE 83.5 beside neighbours at 175 and 196). At clean prices +1,841, and that version nets -47,561 instead of -37,857.
- SKIPPED WEEKS flatter some versions: put_20_4 could not be priced with a credit in the weeks of 2020-03-13 and 2020-03-27, which would have lost 6,846 and 7,233 at zero slippage.
- SLIPPAGE IS A GUESS (5% of premium; no bid/ask data) and it decides the sign. Information only, changes nothing: put_20_8 at clean prices nets +55,323 with none (t 0.87), +31,521 at 1% (t 0.49), +7,921 at 2% (t 0.12). Best of all 12 with no slippage at all: t 1.13. So even with perfect fills, eight years do not separate it from luck, and without its best five weeks the 2% case is negative. Real quotes would settle the cost, not the missing edge.
- PRICE CHECK asked for by the user (s21_fills_20261223.txt; information only, limits chosen after the result): the strikes used were busy (typical volume 36,000+ contracts a day in 2019, about 400,000+ in 2025-26; at most 2% of legs under 1,000 in any year). Patchiness is mostly 2019: closes sat 5.5-8.7% of premium off their neighbours, against 1.3-2.1% in 2025-26. Dropping every doubtful week: put_20_4 -53,334 (344 weeks), put_20_8 -26,214 (384), condor_20_8 -60,342 (354): still all negative. Same sound weeks at 1% slippage: +14,997 (t 0.47), +46,100 (t 0.76), +65,173 (t 0.83): positive, not distinguishable from luck. Actual bid/ask spreads are not in this data, so they remain unmeasured.
