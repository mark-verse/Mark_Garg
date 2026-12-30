# PROGRESS
Status (EOD 2026-12-16): today net PnL ₹0 (no trades) · cumulative ₹0 · drawdown 0% · open RCAs 2 (S1, S2 rejected) · first task tomorrow: verify config/costs.yaml, check the 29 failed bhavcopy dates in fetch_log.csv are all holidays (download finished: 510 days ok, 2024-11-21→2026-12-15), then design S1 width sensitivity on 50/150 and a bid/ask-aware fill model. Iteration-2 commit is local only (push 403); today's later edits are uncommitted per human instruction.

| iter | IST | phase | OOS PF | expectancy | maxDD | net PnL | open RCAs |
|---|---|---|---|---|---|---|---|
| 1 | 19:22 | shutdown-window scaffold | n/a | n/a | n/a | 0 | 0 |
| 2 | 2026-12-16 19:08 | review: data + backtest engine + S1 IS trials | IS PF 3.00 (58 tr) | IS ₹121/tr | IS ₹2,445 | 0 | 0 |
| 9 | 2026-12-20 09:30 | S7 MTM stop on S1 (loss-logic fix) | **IS PF 0.44 vs 3.01 baseline; REJECTED; OOS not run** | IS −₹189/tr | IS ₹14,697 | 0 | 3 |
| 5 | 2026-12-19 | futures signal research S3 | **no signal passes; OOS signs flip** | best IS +4.5 bps/period (t 0.09) | – | 0 | 3 |
| 4 | 2026-12-18 20:50 | all-NSE ranked spread (S2) | **OOS PF 0.08 (52 tr), = random** | OOS −₹1,615/tr | OOS ₹85,006 (halted) | 0 | 2 |
| 3 | 2026-12-18 20:15 | RCA + fix attempts on S1 | **OOS PF 0.45 (49 tr); best-PF variant V3 PF 0.47 (10 tr, still a loss)** | OOS −₹338/tr | OOS ₹22,143 | 0 | 1 |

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

## Iteration 3 (2026-12-18, human-directed after-hours work): RCA + fix attempt on S1
- Result: **S1 FAILED out-of-sample** (2026, 49 trades, net −₹16,569, PF 0.45, maxDD ₹22,143). IS was +₹7,024 (PF 3.00) — small-sample luck. Four fixes tried (stop, edge filter, both, width 50); none validated. Details: rca/RCA-20261218-01.md, backtests/TRIALS.md, backtests/results/compare_*_20261218.txt.
- S1 set to REJECTED, disabled in config. Open RCAs: 1 (RCA-20261218-01, OPEN, no verified fix).
- Needs: capital figure (₹5L is my assumption; all 49 OOS trades exceed the 1% per-trade risk rule at that capital), verified costs, intraday + bid/ask + IV data, and a new strategy idea.

## Iteration 4 (2026-12-18, human-directed): all-NSE cross-sectional strategy S2
- Built: `src/data/fetch_all.py` (all F&O underlyings, 513 days of options data 2024-11-21→2026-12-18; 29 holidays/404 logged), `src/backtest/multi_spread.py` (daily scan of ~245–264 underlyings, ranks by credit ÷ realised-vol fair value, 1% risk sizing, ≤3 positions, §6 halts), `src/analytics/compare_multi.py`. 30 tests pass.
- Result: **S2 FAILED IS and OOS.** OOS 52 trades, −₹83,986, PF 0.08 — same as random picks (median −₹82,830). No gross edge even at zero friction (IS diagnostic). Ranking adds nothing demonstrable. Details: rca/RCA-20261218-02.md, backtests/TRIALS.md.
- Open RCAs: 2 (S1, S2). Both strategies rejected; no strategy in PAPER.
- Caveats: capital ₹10L and 10% slippage are assumptions; EOD data has no bid/ask; no ban list/earnings calendar.

## Iteration 5 (2026-12-18/19, human-directed): root cause across S1–S3 + futures signal research (S3)
- Built: `src/data/fetch_fut.py` (all-underlying futures bhavcopy, 513 days), `src/research/xs_futures.py` + `run_xs.py` (8 pre-registered signals, permutation test, 2× cost / lag 0 / offset checks). 35 tests pass.
- Result: **no signal validated** (IS best +4.5 bps/period t 0.09; OOS signs flip; REV5 t −2.9 OOS). TS-NIFTY trend lags buy&hold. RCA: rca/RCA-20261218-03.md (root causes: no gross edge, friction ≥ edge, regime instability/low power, EOD data too coarse).
- Open RCAs: 3 (S1, S2, S3-general). Nothing in PAPER, nothing LIVE.
- NEEDS: intraday + bid/ask + IV + events data, or a decision to run PAPER forward tests; capital; real broker costs.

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

## Iteration 8 (2026-12-20, human-directed): rigor build-out (12 rules), no new strategy
- Built (all in docs/DECISIONS.md D-001..D-022, each with the failure it answers and a Guard test): tri-state core (`src/core/tri.py`), fixed-shape reports (`report.py`), IST clock/phases, network probe with host fallback (`net.py`), dependency registry (`config/dependencies.yaml`), parameter ledger (`config/parameters.yaml`: 21 params, **12 GUESS**), delta cache, IS/OOS partition that lists exclusions, two-source trading calendar (760 days: 516 TRADING, 243 CLOSED, 1 UNKNOWN), delta sync, data-quality checks, entry gate (`src/risk/gate.py`, unknown => block), paper broker (append-only journal), health checks, daily runner, P&L presentation layer, strategy registry (default-deny), layering test.
- Docs: docs/FAILURE_MODES.md (64 rows, each tied to a test; plus a Known-untested list), docs/EXCLUSIONS.md.
- Verification: 124 tests incl. docs-trace; mutation spot checks: 9 mutants of key rules, all killed (2 survived the first time = real test gaps -> test added: single PRESENT source + UNKNOWN is UNKNOWN).
- Result change: restoring 3 weekend sessions REVERSED the S4 H2 OOS finding (see TRIALS.md CORRECTION R2). S5 stays REJECTED. No strategy is eligible; runner reports DEGRADED (capital, costs, trading-day UNKNOWN; broker NO; git NO).
- Run order: `python -m src.data.build_calendar` -> `python -m src.data.sync` -> `python -m src.execution.runner --refresh` -> `python -m src.analytics.pnl`.
- NEEDS HUMAN DECISION: (1) capital figure; (2) broker + verified charges; (3) GitHub write access for the pushing identity (8+ commits unpushed, push 403); (4) intraday/bid-ask/IV data source; (5) stop searching for an edge on EOD data and move to forward paper tracking? Unanswered: if no decision in 7 days the system stays PAPER with no entries (safe default, D-018).

## Iteration 9 (2026-12-20 ~09:30 IST, human-directed, Ralph): backtest + fix the losing-trade logic
- Case: S1 OOS losers had no exit rule. Pre-registered S7 (TRIALS.md) BEFORE coding: exit when spread buy-back ≥ 3× credit (single GUESS value). Built `mtm_stop_mult` (default OFF), 3 tests, `src/research/run_mtm_stop.py`.
- Result (real data, IS): baseline 58 tr +₹7,055 PF 3.01 → with stop −₹10,972 PF 0.44. 12 stops fired, 11 worse than holding. REJECTED; OOS untouched. Recorded as D-023; S7 REJECTED in registry; LOSS_LEDGER and RCA-01 updated.
- Conclusion: no exit rule on EOD data fixes the loss class; the loss is structural to selling weekly put spreads. No profit-making fix exists in the data we have. The risk-compliant containment stays: S1/S2/S5/S7 blocked, gate blocks sizing > 1% risk.
- Today (Sunday): no trades, no losses; daily report + PNL_SUMMARY regenerated. Tests 127 pass. Not pushed (human instruction).
- Next priority: data (intraday/bid-ask/IV, capital, broker) — no further EOD stop/filter variants.

## RESEARCH PAUSED (2026-12-20, human decision: "Pause research")
No new strategy research or EOD backtest variants until the human supplies the items below. The daily runner and health checks may still run (they only report; PAPER mode, no entries are possible: capital unknown, no eligible strategy).
NEEDS HUMAN DECISION:
1. Capital figure (₹) for sizing and the 1% risk rule.
2. Broker choice and verified charge rates (config/costs.yaml is UNVERIFIED).
3. An intraday + bid/ask + implied-volatility data source (or a broker API) so S1-style structures can be tested on real fills.
4. GitHub write access for the pushing identity (11 commits unpushed; push returned 403).
Resume trigger: any of 1-3 arrives. First task then: re-run S1 family with real fills under a new pre-registration; do not retry EOD stop/filter variants (D-023).

## S8 (ORB, 20 finished stocks) REJECTED (2026-12-22, human "go" on 20 stocks)
TRAIN all cutoffs net<0 after costs; TEST (run once, R=0.50%) n=170 net -12,089 PF 0.55 maxDD 24.4%, no-cost PF 0.88, random-entry p 0.721, 0/5 gates. Details: backtests/TRIALS.md S8 RESULT. Download of remaining 80 stocks still running in the cloud; do not re-run S8 on the same TEST window. NEEDS HUMAN DECISION: next strategy or stop the download; also change Angel One PIN/TOTP/API key and verify cost rates.

## S9 (gap fade) and S10 (open=low/high) REJECTED on TRAIN (2026-12-22)
No finalist; TEST untouched. Gap fade has a pre-cost edge that the assumed costs remove (gap3 +18,630 PF 1.26 but 2x costs -3,035). Decisive unknown: the real brokerage. NEEDS HUMAN DECISION: send the broker's real intraday charge sheet (brokerage per order, any % cap) so a NEW pre-registered gap-fade study can use verified costs; do not re-tune on these TRAIN numbers.

## Re-run with Angel One standard charges (2026-12-22)
Costs now from Angel One's public pricing (brokerage min(Rs 20, 0.1%), min Rs 5; NSE 0.0030699%; STT 0.025% sell; stamp 0.003% buy; SEBI Rs 10/cr; GST 18%). S9/S10 TRAIN unchanged in verdict: no finalist, TEST untouched. Only open item that could change it: whether the user's account is on Angel One's Custom plan (0.03% brokerage). NEEDS HUMAN DECISION: confirm the actual plan from a contract note or the Angel One app (Profile > Brokerage plan), then a NEW pre-registered gap-fade study (single TEST run, p<=0.05) is justified only if the real brokerage is near 0.03%.

## Cost rate fixed (2026-12-22)
Brokerage fixed at the standard Angel One rate (lower of Rs 20 or 0.1%, min Rs 5). To settle which plan the account is on: open one intraday contract note and read the brokerage on a ~Rs 16,000 order (0.1% is about Rs 16; 0.03% is Rs 5). Only a 0.03% reading justifies a NEW pre-registered gap-fade study.

## S11 gap-fade search REJECTED (2026-12-22)
24 variants, both brokerage cases: 0 finalists. The apparent gap-fade profit is a 2021 effect (+34,473 in 2021, negative 2022-2024) concentrated in Adani stocks and short trades. TEST untouched. No strategy has passed any gate. NEEDS HUMAN DECISION: (1) accept that these 20-stock intraday cash strategies do not work after costs and stop, or (2) provide new data/ideas (more stocks once the download finishes; options or a different horizon). Download still running (about 2,660 of 7,800 windows).

## Data check (2026-12-22, 63 stocks, 33.9M minute bars)
13 bars are impossible (open outside the high/low range, or high < low), one per stock in 13 stocks, all at 09:15, mostly 2023-03-03 plus JIOFIN's listing day 2023-08-21. AXISBANK and BANKBARODA (one bar each) are in the 20 tested stocks; the effect on the S8-S11 results is UNKNOWN but at most 2 of ~29,000 usable stock-days. Data left as received from Angel One; nothing edited or filled. HYUNDAI (from 2024-10-22) and JIOFIN (from 2023-08-21) have short histories because they listed then.

## S12 (60 stocks) and S13 (deep analysis) REJECTED (2026-12-22)
S12: 0 of 37 variants pass; the gap-fade profit did not carry over to 40 new stocks. S13: best new rule +19,970 (2021-23), +1,664 (2024), -12,463 (2025-26 test). New data asset: official NSE ex-dates, dividends, splits/bonuses, results dates and raw prices (scripts/fetch_nse_pr.py, src/data/nse_events.py); results dates are missing in the NSE bulletins for 2022-03..2022-12. Angel prices are only partly split-adjusted (CANBK, HAL, NESTLEIND older history).
NEEDS HUMAN DECISION: intraday large-cap cash on Rs 50,000 shows no edge that survives costs. Options: (a) multi-day swing holding with official daily data, (b) wait for the remaining stocks, (c) stop.

## Complete backtest (2026-12-22): 100 stocks of minute data (all in Drive) + NSE daily data 2016-2026
Intraday (S15): 0 of 37 rules pass; every variant loses on the 40 stocks outside the 60-stock test. Line CLOSED.
Multi-day (S14): only monthly momentum shows real stock-picking skill, but it failed its registered 2025-26 test and its drawdown (mean 11-26%) breaks the 8% rule.
NEEDS HUMAN DECISION: (1) start a forward PAPER trial of momentum with the 3 slots staggered over different weeks (no money), or (2) stop active trading research and compare with a plain index fund. The 8% drawdown limit is not changed by the agent.

## Full review (2026-12-22): S16, tested on 2011-2015 data never used before
Staggered momentum is positive in both periods and beats random stocks, but the version registered in advance failed. Corrected: S14 drawdowns were understated (closed trades only).
NEEDS HUMAN DECISION: (1) forward PAPER trial of momentum M126 with 10% stop, three staggered stocks; (2) whether a drawdown of about 15-17% is acceptable, because no tested version meets the 8% limit; (3) whether a long-term Nifty/gold ETF holding without a stop-loss is allowed as a core. The agent changed no limit.

## Paper trial of M126_10 (started 2026-12-23 IST by the human)
Every evening: `python -m src.research.paper_m126 evening`, then commit `state/paper_m126/` and `data/ref/nse_symbolchange.csv`. S17 (Nifty filter) failed and is dropped; S18 (ASM/GSM and tight bands kept out) is part of the locked rules. Over 2011-2021 the rules earned less than the Nifty with dividends (29,037 against 33,533 on Rs 15,000).
NEEDS HUMAN DECISION: none for the trial. If it is ever real money: the size that fits the 8% limit (about Rs 1,500 per stock) leaves little after fixed charges.

## S22 index rebalancing (2026-12-23): FAILED, dropped. AI shadow log ready
S22: 184 buys of joining stocks 2015-2026, +0.04% a trade after costs; 2022-2026 -1.50%, behind the Nifty in 4 of 5 years. The effect is gone, as the pass rule warned.
AI shadow: `strategies/AI_SHADOW_RULES.md`. Every paper signal gets go/no-go and a confidence for each candidate, before the next open; it never changes a trade. After the evening run: `python -m src.research.ai_shadow todo`, `log`, `score`. Verdict once, at 60 scored names from 12 signals.
NEEDS HUMAN DECISION: none.

## Paper trial, 2026-12-24: the first evening run was a day late
The scheduled run of 2026-12-23 fired but reached the session only on 2026-12-24 at 20:41 IST. The first decision was therefore not written down before the open: the fill (6 KALYANKJIL at 718.42) comes from replaying the locked rules on the lists dated 23 December, and is marked LATE. Ranking of that evening, recomputed on 24 December: KALYANKJIL, LAURUSLABS, ETERNAL, COFORGE, PAYTM, GLENMARK.
AI shadow: this signal was never rated (six names). It is not filled in later. The score program cannot show it as MISSED because no decision row exists, so it is recorded here.
NEEDS HUMAN DECISION: add a second run early in the morning as a safety net, so that a late evening run is still caught before 09:15.

## S23, ideas from 11 broker guides (2026-12-25): one of the three ideas with a pass rule passes
Read completely; most of it (open interest, option chain, scalping, option spreads) was already tested here and dropped. New and tested on NSE prices, rules pushed before the run:
- PASS: the Rs 35,000 the trial leaves idle, in a growth-type liquid ETF (LIQUIDCASE): 1,635 in the last 252 sessions after costs, 1,125 after 31.2% tax, deepest fall 0.01%. Limit orders only: in 2024-25 it often opened 0.5% to 4.5% too high.
- FAIL: a momentum index fund instead of three stocks; a Nifty core, the guides' 75/15/10 mix and a half Nifty/half gold mix under the 8% limit.
- Tax, never counted before: about 9% of the strategy's profit, nothing for the Nifty fund. After tax 0 of 21 runs beat the fund in 2011-2021 and 17 of 21 in 2022-2026. The trial's bar is unchanged.
- The worst fall stayed within Rs 4,000 in 0 of 42 runs: at its present size the trial cannot become real money under the 8% limit.
- A GTT stop at Angel One would have failed on 17 of 979 stops.
- Arithmetic from the savings guide: Rs 1,000 saved a month adds Rs 12,000 a year; the locked rules averaged Rs 2,578 a year after tax in 2022-2026.
NEEDS HUMAN DECISION: show the idle Rs 35,000 in LIQUIDCASE as a second paper account beside the locked trial, with an after-tax line. It is a holding without a stop-loss, so PROMPT.md section 6 needs the human's exception. Nothing is started.

## S24 and ideas from the user's m_daily report (2026-12-30)
- Luck test (defined before the run): the momentum rules' lead over the Nifty fund is not shown to be more than luck (0.6 to 0.8 standard errors, 2 needed; 429 to 1,620 trades needed). It now prints beside the trial's verdict; the bar is unchanged.
- Added: tests that fail on order-placing code or a credential in a file; all tests run with the network blocked; a red-flag search list for the AI shadow rating, before its first use. The evening code blocks any ASM/GSM stage, so m_daily's stage-reading bug cannot occur here.
- Not taken: fundamentals, pump and mood scores (untested weights, no past data to test them; re-filtering a locked trial is ruled out).
- NSE files, decided by the human 2026-12-30: collection stays automatic (they first chose by hand, then asked for automation), knowing NSE's terms of use restrict automated collection and storing. NSE's own MCP server is the sanctioned route but, as used in m_daily, gives prices and corporate actions, not the band or ASM/GSM lists the trial needs.
- The evening run now stops, writing nothing, if a session is missing between NSE's files (checked from each file's previous closes).
NEEDS HUMAN DECISION: who can see this repository.
