# Decision log: the failure next to the fix
Every rule in this system exists because of a named failure. If you are about to remove or loosen something, find its D-id here first; the **Guard** line is the test that will fail if you undo it.
`Incident` is labelled **OBSERVED** (it happened in this project, with evidence) or **ANTICIPATED** (no failure yet; the rule comes from PROMPT.md or a known hazard; it must be revisited once reality answers). Nothing is marked OBSERVED without evidence in the repo.
tests/test_docs_trace.py checks that every D-id used anywhere in the code/config is defined here and that every Guard test exists.

## D-001 Phantom expiries made results depend on how much history was loaded
- Incident (OBSERVED, 2026-12-18): the same S1 baseline gave 48 trades / −₹10,645 loading all history and 49 / −₹16,569 loading from 2025-11-01. The engine built its expiry list from every contract row, including far-dated contracts NSE later re-dated (e.g. 2026-03-26). `src/data/quality.py::phantom_expiries` lists 11 such dates in the data.
- Decision: an expiry exists only if that contract traded ON its expiry date. Fixed in `src/backtest/eod_spread.py`; documented S1 IS moved +₹7,024 → +₹7,055 (no verdict changed). Evidence: rca/RCA-20261218-04.md.
- Guard: tests/test_eod_spread.py::test_phantom_expiry_is_ignored_and_gate_unknown_means_no_trade
- Revisit when: `src/backtest/multi_spread.py` (S2) is audited for the same construction (OPEN).

## D-002 "Did not run" looked identical to "ran and made nothing"
- Incident (OBSERVED, found 2026-12-20): reports/PNL_SUMMARY.md showed three days of ₹0 and silently omitted five trading days with no record at all (2026-12-11, 14, 15, 17, 18).
- Decision: `state/run_log.jsonl` gets one line per run; the summary marks days without a record NOT_RUN with `—`; `NOTHING_TO_DO` is only returned when every check is YES, otherwise `DEGRADED`; ratios on zero trades are `n/a`.
- Guard: tests/test_pnl.py::test_day_without_run_record_is_not_run_and_dash_not_zero ; tests/test_runner.py::test_unknown_inputs_make_status_degraded_never_nothing_to_do
- Revisit when: a notification channel exists (today an alert is only a line in state/ALERTS.md; nobody is paged).

## D-003 In-sample / out-of-sample boundary leaks and silent drops
- Incident (OBSERVED): the S1 entry of 2025-12-31 expires 2026-01-06, so its result is decided by OOS data. Later (2026-12-20) the S5 driver's own filter dropped that trade before the report that was meant to list it, so the exclusion was invisible.
- Decision: `src/core/windows.py::partition` returns `is / oos / straddling / unsettled`; drivers print what was excluded from both windows.
- Guard: tests/test_windows.py::test_incident_d003_straddling_trade_belongs_to_neither_window_and_is_listed
- Revisit when: the split itself (2025-12-31, a GUESS in config/parameters.yaml) is replaced by walk-forward.

## D-004 Lot size is a property of the CONTRACT, and I mis-diagnosed it once
- Incident (OBSERVED): PROGRESS/TRIALS flagged "2025-01-24 reports lot 25 amid lot-75 neighbours" as a data quirk. The data says the 2025-01-30 NIFTY expiry genuinely carried lot 25 while later expiries carried 75 on the same day; across 12,384 (underlying, expiry, day) groups there are 0 with two lot sizes, and 0 lot changes within 14 days of expiry on any NIFTY option contract.
- Decision: check the two invariants that would corrupt P&L (one lot per contract-day; no change inside the live window); stop calling per-contract lot differences anomalies.
- Guard: tests/test_quality.py::test_incident_d004_old_contract_lot_beside_new_lot_is_not_a_violation ; tests/test_quality.py::test_lot_change_inside_live_window_is_violation
- Revisit when: the first real violation appears (then the 35-day window, a GUESS, gets measured).

## D-005 A 404 is not a holiday, and "weekdays only" is not "all sessions"
- Incident (OBSERVED, 2026-12-19/20): 29 weekday HTTP-404 dates were recorded as holidays from a single source; the downloaders only looked at weekdays and so never saw three special sessions: Sat 2025-02-01 (Budget), Sun 2026-02-01 (Budget), Sun 2026-11-08 (Muhurat). With those days restored, S4's out-of-sample conditional result reversed (H2 1.89 vs 1.03 became 1.31 vs 1.47 vol-pts) and S5's in-sample random-subset p moved 0.334 → 0.270; no strategy verdict changed.
- Decision: a day is TRADING only if F&O bhavcopy AND the index file exist; CLOSED only if both are absent AND old enough to be published; anything else is UNKNOWN. All 760 calendar days (weekends too) are classified in data/ref/holidays.csv; confirmed days are never re-probed.
- Guard: tests/test_calendar.py::test_incident_one_source_only_is_unknown_not_holiday ; tests/test_calendar.py::test_incident_weekend_special_session_is_trading
- Limit: both sources are NSE publications, so independence is partial (stated in the check text). A third source (NSE's own holiday list) is not reachable from this environment.

## D-006 The data host fails independently of the data
- Incident (OBSERVED): `nsearchives.nseindia.com` returned HTTP 000 for every path on 2026-12-19/20 and curl-92 (HTTP/2 INTERNAL_ERROR) for the index path on 2026-12-18, while `archives.nseindia.com` served identical files. The old fetchers hard-coded the failing host and each had its own retry loop.
- Decision: hosts, timeout, retries and fallback live in config/dependencies.yaml; one download feeds all stores; truncated bodies are not trusted; partial files are deleted; a host error is UNKNOWN, never "absent".
- Guard: tests/test_net.py::test_incident_primary_host_down_fallback_serves ; tests/test_net.py::test_truncated_body_is_not_trusted_and_leaves_no_partial_file
- Revisit when: publication times and outage frequency have been logged (timeouts and retries are GUESSes).

## D-007 Push to GitHub fails (403) and a hook keeps demanding it
- Incident (OBSERVED): `git push` returns 403 ("denied to Bubesh27") since the environment switch; the Stop hook repeatedly asks to push 8 commits while the user said to skip pushing.
- Decision: no trading, data or reporting path depends on push; the health check surfaces the unpushed count as NO (visible), never as a crash; the user's instruction outranks the hook.
- Guard: tests/test_health.py::test_incident_d007_unpushed_commits_are_visible_not_fatal_and_unknown_upstream_is_unknown
- Revisit when: the human grants write access or changes the instruction.

## D-008 Unknown capital, broker and human decisions
- Incident (OBSERVED): `capital_inr` and `broker` are null (NEEDS HUMAN DECISION). Earlier backtests used ₹5L / ₹10L that I assumed; no one gave those numbers.
- Decision: while capital is unknown no position can be sized (gate: UNKNOWN → block); the runner never substitutes a default; assumed capital in research is labelled assumed.
- Guard: tests/test_runner.py::test_incident_missing_capital_blocks_a_plan_that_otherwise_looks_perfect ; tests/test_health.py::test_incident_d008_null_capital_is_unknown_and_missing_broker_is_no
- Revisit when: the human sets capital and broker.

## D-009 One weak signal is not confirmation
- Incident (OBSERVED): S1's realised-vol edge filter alone removed 31 winners (−64% of in-sample profit) and did not fix the 2026 loss; S5's single VIX gate was indistinguishable from random subsets in-sample (p 0.27) and lost out-of-sample (PF 0.61); S4's conditional (VIX/RV ≥ 1.2) looked better out-of-sample until the missing sessions were restored, then did not.
- Decision: act only on ≥ 2 YES signals from different families and no NO; exactly one confirming family is UNKNOWN (route to a secondary check).
- Guard: tests/test_tri.py::test_two_signals_same_group_count_once ; tests/test_tri.py::test_any_disagreement_blocks_even_with_two_yes
- Revisit when: a validated strategy defines its own independent signal families (today none exists).

## D-010 Costs were never verified
- Incident (OBSERVED): config/costs.yaml says "UNVERIFIED"; only STT came from PROMPT.md; every P&L number depends on the rest.
- Decision: `costs_verified` is UNKNOWN until `verified_on` is set in config/dependencies.yaml, and stale after 31 days (PROMPT §3).
- Guard: tests/test_health.py::test_incident_d010_unverified_costs_are_unknown_and_stale_costs_are_no
- Revisit when: the broker is chosen and its charges page can be read.

## D-011 Recompute only what changed; cross-check what can be cross-checked
- Incident (OBSERVED): D-001 showed results silently depend on inputs; every experiment recomputed everything (S1–S5 each re-ran full backtests).
- Decision: results are cached by sha1 of (name, params, code that changes results, data manifest); a corrupt entry is a miss; the calendar and the sync only touch unconfirmed / missing days; NIFTY F&O underlying vs index close is cross-checked (516/516 days agree to 0.000 bps).
- Guard: tests/test_cache.py::test_hit_miss_and_invalidation_on_code_and_data ; tests/test_cache.py::test_corrupt_cache_entry_is_a_miss_not_a_hit ; tests/test_quality.py::test_price_crosscheck_disagreement_is_no_and_agreement_yes
- Revisit when: the tolerance (1 bp, a GUESS) meets its first real deviation.

## D-012 Connectors advertise more than the plan delivers
- Incident (OBSERVED, 2026-12-19): FMP resolves NSE symbols but denies prices, quotes, index data and the earnings calendar on this plan; TEXT TO QUANT's plan is crypto-only; Alpha Vantage is US-focused; the NSE connector is end-of-day only. None provides Indian intraday, option-chain bid/ask or IV.
- Decision: capability is recorded in config/dependencies.yaml; a plan-tier denial is never retried; strategies needing missing data stay INSUFFICIENT DATA (not "zero edge").
- Guard: none automated (platform facts); config/dependencies.yaml `paid_data_connectors` has retries: 0 and is validated by tests/test_params.py::test_dependency_registry_complete_for_every_external_input
- Revisit when: a broker API or a higher plan is connected.

## D-013 Peeking and trial accounting
- Incident (OBSERVED): 2026 realised volatility (~15%) was printed before S1 fixes were designed; S5's out-of-sample result was produced twice (first on the buggy engine, then after the D-001 fix, rules unchanged).
- Decision: hypotheses and gates are pre-registered in backtests/TRIALS.md before any run; every extra run is disclosed there; promotion gates are the human's PROMPT §7 numbers.
- Guard: none automated (process). Ledger values checked by tests/test_params.py::test_ledger_valid_every_value_has_basis_case_and_guess_has_review_trigger
- Revisit when: a second operator or automation runs experiments (then trial counts need to be machine-recorded).

## D-014 Strategy status is default-deny and machine-readable
- Incident (OBSERVED): status lived only in prose (strategies/REGISTRY.md); a rejected strategy could be re-enabled by omission or typo.
- Decision: strategies/registry.yaml is authoritative; unknown id or invalid status blocks; only PAPER (paper) / LIVE_CANDIDATE, LIVE (live) can open positions.
- Guard: tests/test_gate.py::test_strategy_not_in_registry_is_blocked ; tests/test_runner.py::test_shape_is_identical_for_every_outcome
- Revisit when: promotion is automated.

## D-015 No bid/ask exists, so liquidity cannot be judged
- Incident (OBSERVED): all data is end-of-day; PROMPT §6 requires a bid–ask spread filter.
- Decision: spread unknown ⇒ UNKNOWN ⇒ entry blocked; the 10% limit is a GUESS with no data to calibrate.
- Guard: tests/test_gate.py::test_every_missing_input_is_unknown_and_blocks_not_assumed_ok
- Revisit when: bid/ask data exists.

## D-016 Journal integrity and retries
- Incident (ANTICIPATED; no trade has ever been journaled): a timeout followed by a retry double-books an order; a hand edit changes history; PROMPT §8 says never edit history.
- Decision: append-only journal, deterministic trade ids from an idempotency key, closes are new `-X` rows, reconcile() verifies arithmetic and references, a foreign file is never appended to.
- Guard: tests/test_paper.py::test_retry_with_same_key_is_idempotent ; tests/test_paper.py::test_reconcile_detects_tampered_arithmetic_and_orphans ; tests/test_paper.py::test_foreign_journal_is_never_appended_to
- Revisit when: the first real paper trade exposes a failure.

## D-017 Cautious on entries, permissive on exits
- Incident (ANTICIPATED; from PROMPT §2/§6): under ambiguity, adding risk is the dangerous direction; reducing risk never is.
- Decision: every entry input missing or unknown blocks; exits are never blocked by gate, kill switch or rate limit; the broker re-checks kill switch, stop-loss and rate limit itself (defence in depth).
- Guard: tests/test_gate.py::test_exit_is_never_blocked_by_missing_information ; tests/test_paper.py::test_close_computes_pnl_charges_and_works_with_kill_switch ; tests/test_paper.py::test_kill_switch_rejects_entries_even_if_gate_allows
- Revisit when: a stuck-position incident shows exits need their own rules (e.g. stale-mark exits).

## D-018 Layers that change at different speeds stay separate
- Incident (OBSERVED): the D-001 fix lived in the experimental backtest engine and changed documented S1 numbers; the cost model sat under `backtest/` although execution needs it.
- Decision: core ← data/risk/strategies ← execution ← analytics (presentation); backtest/research are experimental and may not be imported by the stable layers; the cost model moved to src/core with a shim at the old path.
- Guard: tests/test_layering.py::test_no_forbidden_imports
- Revisit when: a layer needs something from a higher one (move the code down instead of allowing the import).

## D-019 Ban list and event calendar have no source
- Incident (OBSERVED): PROMPT §3/§6 require the F&O ban list and event-risk handling; no dataset for either exists.
- Decision: both are gate inputs that default to UNKNOWN, so entries stay blocked rather than assuming "not banned / no event".
- Guard: tests/test_gate.py::test_every_single_guard_blocks_on_its_own
- Revisit when: sources are connected.

## D-020 The strategy plug-in interface is a guess
- Incident (ANTICIPATED): no validated strategy exists, so `Plan` has never carried a real one.
- Decision: strategies cannot override runner-owned facts (kill switch, calendar, capital, account state, data checks); the interface is marked GUESS and revised when the first strategy is validated.
- Guard: tests/test_runner.py::test_strategy_cannot_override_runner_owned_fields
- Revisit when: the first strategy reaches PAPER.

## D-021 Numbers nobody has measured
- Incident (OBSERVED): S2 in-sample gross went from −₹11,239 (zero slippage, zero costs) to −₹178,922 with 10% slippage alone, a swing of ≈ ₹168k (backtests/TRIALS.md S2, rca/RCA-20261218-02.md); most cutoffs in S1–S5 (2% OTM, width 100, 20-day lookback, 1.2 ratio, 2025-12-31 split) were never derived from a case.
- Decision: config/parameters.yaml lists every cutoff as SPEC / EVIDENCED / GUESS with a basis and a "review when"; the daily report prints how many GUESSes are in effect.
- Guard: tests/test_params.py::test_ledger_values_equal_code_constants ; tests/test_params.py::test_guess_params_are_listed_never_hidden
- Revisit when: each GUESS's `review_when` fires.

## D-022 A stop can never lose more than the defined maximum
- Incident (OBSERVED, S2 build): an exit buy-back with 10% slippage once exceeded the spread width (an ITC trade showed R −1.42, worse than the defined max loss).
- Decision: exit buy-back is capped at the spread width (also in the stop check).
- Guard: tests/test_multi_spread.py::test_loss_never_exceeds_defined_max_loss_plus_costs
- Revisit when: real fills show a loss beyond the defined maximum (gaps through both strikes at settlement).

## D-023 A mark-to-market stop on the S1 spread was tested and REJECTED; the option stays in code but OFF
- Incident (OBSERVED, 2026-12-20): S1 OOS losers (6 of 49, about −₹6k each) had no exit rule (PROMPT §6 requires one). Pre-registered S7: exit when the spread's buy-back cost ≥ 3× credit. In-sample result: 58 trades, net −₹10,972 (baseline +₹7,055), PF 0.44 vs 3.01; the stop fired on 12 trades and on 11 of them ended WORSE than holding to expiry (e.g. 2025-04-04: −₹6,102 vs baseline +₹141). Weekly NIFTY option marks swing through the stop level and recover; a close-based stop sells those dips.
- Decision: `mtm_stop_mult` exists in `src/backtest/eod_spread.py` for reproducibility but defaults to None and S7 is REJECTED in the registry; OOS was NOT run (pre-registered: OOS only after an IS pass). Do not enable it, and do not sweep the multiplier after seeing this: a different value would be a new pre-registered trial.
- Guard: tests/test_eod_spread.py::test_mtm_stop_fires_when_buyback_reaches_mult_times_credit ; tests/test_eod_spread.py::test_mtm_stop_not_fired_below_threshold_and_default_off ; tests/test_eod_spread.py::test_mtm_stop_missing_marks_are_counted_not_guessed
- Revisit when: intraday data exists (a stop on real fills could behave differently), or a stop is proposed that is not a close-based mark trigger.

## D-024 Tests must not depend on the live capital setting
- Incident (OBSERVED, 2026-12-21): setting `capital_inr: 50000` in config/settings.yaml broke two tests (test_health, test_runner) that copied the live settings and silently assumed capital was null. A real configuration change made the suite fail for the wrong reason, and could equally have hidden a regression.
- Decision: tests that are about UNKNOWN capital set `capital_inr: None` explicitly in their synthetic root. Live config is a starting point, never a test fixture's assumption.
- Guard: tests/test_health.py::test_incident_d008_null_capital_is_unknown_and_missing_broker_is_no ; tests/test_runner.py::test_unknown_inputs_make_status_degraded_never_nothing_to_do
- Revisit when: more config values are added that tests copy from the live files.

## D-025 A minute-bar stock-day is usable only with all 360 bars 09:15–15:14; nothing is filled
- Incident (OBSERVED, 2026-12-21): a 2-window SBIN download test showed the "375 bars per day" assumption was wrong. Most days are continuous 09:15–15:14 then a gap and one stray late bar (15:29, or 15:38/15:39 from 2026-12-07); two days have the full 375; the 2026-11-08 Sunday special session has 56 bars. A rule that needed the 15:15 bar would have failed on most days, and filling the gap would have invented prices.
- Decision: S8 Amendment 1: usable day = all minutes 09:15..15:14 present; later bars ignored and counted; exit uses the 15:14 close; partial days and days whose open jumps > 20% from the previous close (possible unadjusted corporate action) are excluded AND counted per stock. Written into TRIALS.md before any ORB result existed.
- Guard: tests/test_orb.py::test_partial_or_missing_minutes_day_is_unusable_never_filled ; tests/test_run_orb.py::test_train_and_test_windows_split_on_the_fixed_date_and_every_skip_is_counted
- Revisit when: the full download's per-stock quality table (partial / UNKNOWN counts) is read; if a large share of days is excluded the amendment must be re-examined, not the data massaged.

## D-026 Costs are charged on every ORB trade, wins and losses, and the no-cost figure is always printed beside it
- Incident (ANTICIPATED, from the human's brief and the voice walk-through: a 1R win nets about 85% of R after ≈ ₹65–75 of fixed costs, a loss costs more than 1R): a strategy that looks fine before costs can lose after them, especially with a tight stop and small lots. Equity intraday rates (`eq_*` in config/costs.yaml) are UNVERIFIED from memory.
- Decision: `equity_intraday_charges` is applied to both legs of every trade in `orb.settle`; the driver prints after-costs, no-costs and 2× costs for every variant.
- Guard: tests/test_orb.py::test_costs_charged_on_wins_and_losses_and_never_negative ; tests/test_run_orb.py::test_stage_a_and_b_run_and_charge_costs_on_every_trade
- Revisit when: the human verifies the rates against the broker's charge sheet.
