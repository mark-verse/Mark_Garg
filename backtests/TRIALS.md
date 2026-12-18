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
