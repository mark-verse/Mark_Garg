# Loss ledger
No trades, no losses.

## Backtest losses (simulated; NOT paper/live) — S1 baseline, otm 2% / width 100 / 1 lot
| id | entry→expiry | loss ₹ | R | class | note |
|---|---|---|---|---|---|
| BT-S1-IS-1 | 2024-12-13→12-19 | −2,445 | −1.02 | A (+D sizing) | NIFTY −3.3% |
| BT-S1-IS-2 | 2025-02-07→02-13 | −1,038 | −0.15 | A | partial breach |
| BT-S1-IS-3 | 2025-12-24→12-30 | −33 | −0.00 | A | costs > credit |
| BT-S1-OOS-1 | 2026-01-07→01-13 | −22 | – | A | costs > credit |
| BT-S1-OOS-2 | 2026-02-25→03-02 | −5,276 | – | C/D | NIFTY −2.4%; RCA-20261218-01 |
| BT-S1-OOS-3 | 2026-03-18→03-24 | −6,189 | – | C/D | −3.6% |
| BT-S1-OOS-4 | 2026-03-25→03-30 | −6,113 | – | C/D | −4.2% |
| BT-S1-OOS-5 | 2026-05-06→05-12 | −6,219 | – | C/D | −3.9% |
| BT-S1-OOS-6 | 2026-09-23→09-29 | −6,422 | – | C/D | −3.1% |

## Stop-rule experiment on the same losers (2026-12-20, S7; simulated)
Adding a mark-to-market stop (exit at 3× credit buy-back) did not fix the loss class C/D trades: IS net −₹10,972 vs +₹7,055 baseline; 11 of 12 stops ended worse than holding. Loss logic conclusion: the large losses are the price of selling weekly put spreads with ≈ 5% win/loss asymmetry (avg win ₹318 vs avg loss ₹5,040 OOS); no close-based exit separates them from recoverable dips. The only compliant containment is non-entry (S1 REJECTED, gate blocks it; capital unknown). See D-023.
