# Strategy registry

| id | strategy | status | data basis | OOS trades | PF | expectancy | maxDD | notes |
|---|---|---|---|---|---|---|---|---|
| S1 | NIFTY weekly bull-put credit spread, expiry-to-expiry, EOD entry | **REJECTED (failed OOS)** | NSE EOD bhavcopy only | 49 | 0.45 | −₹338/tr | ₹22,143 (4.4% of assumed ₹5L) | OOS 2026: −₹16,569. IS +₹7,024 was small-sample luck. 24 configs tried; no fix validated (RCA-20261218-01). Do not paper-trade. |
| S2 | Cross-sectional EOD credit spread across all NSE F&O underlyings, ranked by credit/fair-value (src/backtest/multi_spread.py) | **REJECTED (failed IS & OOS)** | NSE EOD bhavcopy (all F&O) | 52 | 0.08 | −₹1,615/tr | ₹85,006 (8.5% of assumed ₹10L, halted) | OOS −₹83,986; same as random picks (−₹82,830 median). No gross edge before friction (IS diagnostic). RCA-20261218-02. |
| S3 | Futures long/short signal research (REV1, REV5, MOM20, MOM60, OIPRICE, BASIS, LOWVOL, TS-NIFTY), top-60 liquid | **NOT VALIDATED (all 8 failed gates)** | NSE EOD futures bhavcopy | OOS 11–78 periods | – | see TRIALS.md | – | No signal passes IS gates; OOS signs unstable. RCA-20261218-03. |

- S4 (India VIX variance-risk-premium study): premium real (IS +3.0, OOS +1.4 vol-pts); not a strategy.
- S5 VIX-gated NIFTY bull-put spread: REJECTED 2026-12-18 (IS C2 control p 0.33; OOS −₹2,498 PF 0.61, 17 trades). S1 remains disabled.
