# Failure modes: how each part can fail or be misused, and what happens (one line each)
Every row points at a test (`tests/…::name`) that makes the sentence true. tests/test_docs_trace.py fails if a referenced test does not exist.
Anything we could not test is in the last section, listed as untested; a part with an untested failure mode is not "finished", it is only built.

| # | Part | Failure / misuse | What happens | Test |
|---|---|---|---|---|
| 1 | net.probe | primary host down | falls back to the next host, result PRESENT from it | tests/test_net.py::test_incident_primary_host_down_fallback_serves |
| 2 | net.probe | every host errors | UNKNOWN (never ABSENT, never 'holiday') | tests/test_net.py::test_all_hosts_erroring_is_unknown_never_absent |
| 3 | net.probe | 404 | ABSENT from that host, no retry burst; single-source claim only | tests/test_net.py::test_404_is_absent_and_not_retried_on_that_host |
| 4 | net.probe | 404 on one host, other host erroring | ABSENT but marked as needing a second source | tests/test_net.py::test_404_plus_other_host_erroring_is_absent_single_source_only |
| 5 | net.probe | truncated/empty download | not trusted, partial file deleted, UNKNOWN | tests/test_net.py::test_truncated_body_is_not_trusted_and_leaves_no_partial_file |
| 6 | net.probe | 403 / 429 / 5xx | UNKNOWN | tests/test_net.py::test_403_429_5xx_are_unknown |
| 7 | calendar | only one source says closed | UNKNOWN, not CLOSED | tests/test_calendar.py::test_incident_one_source_only_is_unknown_not_holiday |
| 8 | calendar | weekend special session | TRADING, data is fetched | tests/test_calendar.py::test_incident_weekend_special_session_is_trading |
| 9 | calendar | files not yet published (today) | UNKNOWN until old enough | tests/test_calendar.py::test_too_recent_absence_is_unknown_not_closed |
| 10 | calendar | date missing from calendar | UNKNOWN | tests/test_calendar.py::test_missing_from_calendar_is_unknown |
| 11 | calendar | crash while writing | atomic replace, no half-written calendar | tests/test_calendar.py::test_write_is_atomic_and_roundtrips |
| 12 | calendar | re-checking settled days | confirmed days skipped, UNKNOWN re-probed | tests/test_calendar.py::test_delta_confirmed_days_are_never_reprobed_unknown_are |
| 13 | quality.coverage | a trading day has no file | NO, first missing days listed | tests/test_quality.py::test_coverage_missing_trading_day_is_no |
| 14 | quality.coverage | old calendar day unresolved | UNKNOWN (completeness cannot be claimed) | tests/test_quality.py::test_coverage_old_unknown_day_is_unknown_not_yes |
| 15 | quality.freshness | data behind by >1 trading day | NO; weekends/holidays are not counted | tests/test_quality.py::test_freshness_counts_trading_days_not_calendar_days |
| 16 | quality.lot | contract lot changes while live | NO | tests/test_quality.py::test_lot_change_inside_live_window_is_violation |
| 17 | quality.lot | old and new lot beside each other (legit) | YES, not flagged | tests/test_quality.py::test_incident_d004_old_contract_lot_beside_new_lot_is_not_a_violation |
| 18 | quality.lot | no data to check | UNKNOWN, not YES | tests/test_quality.py::test_lot_check_with_no_data_is_unknown_not_yes |
| 19 | quality.price | two NSE sources disagree | NO | tests/test_quality.py::test_price_crosscheck_disagreement_is_no_and_agreement_yes |
| 20 | quality.price | nothing to compare | UNKNOWN | tests/test_quality.py::test_price_crosscheck_without_overlap_is_unknown |
| 21 | gate | any single guard violated | BLOCK, that guard named | tests/test_gate.py::test_every_single_guard_blocks_on_its_own |
| 22 | gate | any input missing | BLOCK as UNKNOWN, never assumed OK | tests/test_gate.py::test_every_missing_input_is_unknown_and_blocks_not_assumed_ok |
| 23 | gate | empty request | BLOCK listing every unknown | tests/test_gate.py::test_empty_request_is_blocked_and_says_why |
| 24 | gate | strategy not in registry | BLOCK | tests/test_gate.py::test_strategy_not_in_registry_is_blocked |
| 25 | gate | LIVE without broker session | BLOCK | tests/test_gate.py::test_live_mode_needs_broker_session_and_live_status |
| 26 | gate | naive timestamp | ValueError, no guessed timezone | tests/test_gate.py::test_naive_datetime_is_rejected_not_guessed |
| 27 | gate | exit requested while info is missing | exit allowed | tests/test_gate.py::test_exit_is_never_blocked_by_missing_information |
| 28 | confirm() | one or same-family signals | UNKNOWN (needs secondary check) | tests/test_tri.py::test_two_signals_same_group_count_once |
| 29 | confirm() | a signal disagrees | NO even with two YES | tests/test_tri.py::test_any_disagreement_blocks_even_with_two_yes |
| 30 | all_of | nothing was checked | UNKNOWN, not YES | tests/test_tri.py::test_empty_is_unknown_not_yes |
| 31 | paper broker | order retried | second write ignored | tests/test_paper.py::test_retry_with_same_key_is_idempotent |
| 32 | paper broker | gate said block | rejected, nothing journaled | tests/test_paper.py::test_blocked_decision_writes_nothing |
| 33 | paper broker | kill switch + entry | rejected even if gate allowed | tests/test_paper.py::test_kill_switch_rejects_entries_even_if_gate_allows |
| 34 | paper broker | no stop-loss | rejected | tests/test_paper.py::test_order_without_stop_is_rejected |
| 35 | paper broker | 3 orders in one second | third rejected | tests/test_paper.py::test_rate_limit_two_per_second |
| 36 | paper broker | close twice / unknown id / wrong leg count | rejected | tests/test_paper.py::test_double_close_and_unknown_id_rejected |
| 37 | paper broker | foreign file at journal path | refuses to append | tests/test_paper.py::test_foreign_journal_is_never_appended_to |
| 38 | paper broker | journal edited by hand | reconcile() reports NO | tests/test_paper.py::test_reconcile_detects_tampered_arithmetic_and_orphans |
| 39 | runner | registry says PAPER, code missing | ERROR report, same shape, notify | tests/test_runner.py::test_shape_is_identical_for_every_outcome |
| 40 | runner | strategy overrides runner-owned fields | ERROR | tests/test_runner.py::test_strategy_cannot_override_runner_owned_fields |
| 41 | runner | capital unknown, plan perfect | BLOCKED, nothing journaled | tests/test_runner.py::test_incident_missing_capital_blocks_a_plan_that_otherwise_looks_perfect |
| 42 | runner | any check unknown | DEGRADED, never NOTHING_TO_DO | tests/test_runner.py::test_unknown_inputs_make_status_degraded_never_nothing_to_do |
| 43 | runner | calendar unknown for today | day_state UNKNOWN reported | tests/test_runner.py::test_unknown_calendar_day_is_reported_not_assumed_closed_or_open |
| 44 | runner | later audit needs to know it ran | one run_log line per run | tests/test_runner.py::test_run_log_distinguishes_ran_from_did_not_run |
| 45 | health | unpushed commits / no upstream | NO / UNKNOWN, never fatal | tests/test_health.py::test_incident_d007_unpushed_commits_are_visible_not_fatal_and_unknown_upstream_is_unknown |
| 46 | health | capital null / broker null | UNKNOWN / NO | tests/test_health.py::test_incident_d008_null_capital_is_unknown_and_missing_broker_is_no |
| 47 | health | costs unverified or stale | UNKNOWN / NO | tests/test_health.py::test_incident_d010_unverified_costs_are_unknown_and_stale_costs_are_no |
| 48 | health | MODE=LIVE | never reported healthy | tests/test_health.py::test_live_mode_is_never_reported_healthy |
| 49 | health | kill switch present | NO | tests/test_health.py::test_kill_switch_file_is_detected |
| 50 | pnl report | day with no run record | NOT_RUN and `—`, not 0 | tests/test_pnl.py::test_day_without_run_record_is_not_run_and_dash_not_zero |
| 51 | pnl report | zero closed trades | ratios `n/a`, not 0% | tests/test_pnl.py::test_no_closed_trades_gives_na_not_zero_percent |
| 52 | pnl report | only losers | profit factor 0, loss shown | tests/test_pnl.py::test_losses_only_gives_profit_factor_zero_not_na |
| 53 | windows | trade straddles IS/OOS | listed, belongs to neither | tests/test_windows.py::test_incident_d003_straddling_trade_belongs_to_neither_window_and_is_listed |
| 54 | windows | expiry beyond last data day | 'unsettled', neither win nor loss | tests/test_windows.py::test_unsettled_trade_is_neither_win_nor_loss |
| 55 | cache | code/params/data changed | key changes, recompute | tests/test_cache.py::test_hit_miss_and_invalidation_on_code_and_data |
| 56 | cache | corrupt cache file | treated as a miss | tests/test_cache.py::test_corrupt_cache_entry_is_a_miss_not_a_hit |
| 57 | cache | only one leg's parameter changed | only that leg recomputes | tests/test_cache.py::test_unchanged_param_keeps_hit_when_unrelated_param_differs_per_leg |
| 58 | engine | phantom expiry date | ignored | tests/test_eod_spread.py::test_phantom_expiry_is_ignored_and_gate_unknown_means_no_trade |
| 59 | engine | exit slippage beyond spread width | loss capped at defined max | tests/test_multi_spread.py::test_loss_never_exceeds_defined_max_loss_plus_costs |
| 60 | layering | stable layer imports experimental code | build fails | tests/test_layering.py::test_no_forbidden_imports |
| 61 | ledger | cutoff without basis / GUESS without review trigger | build fails | tests/test_params.py::test_ledger_valid_every_value_has_basis_case_and_guess_has_review_trigger |
| 62 | ledger | code constant drifts from ledger | build fails | tests/test_params.py::test_ledger_values_equal_code_constants |
| 63 | ledger | risk limit loosened | build fails | tests/test_params.py::test_risk_limits_were_not_loosened_vs_prompt |
| 64 | registry | external input added without timeout/fallback/safe default | build fails | tests/test_params.py::test_dependency_registry_complete_for_every_external_input |

## Known untested (listed, not hidden)
- `net.curl_runner` against the real network: only exercised by running the CLIs (build_calendar, sync, runner --refresh), not by a unit test.
- `runner._refresh` end-to-end and `health.unpushed_commits` real git path: run by hand on 2026-12-20, not in the suite.
- Multi-leg exit charges in `PaperBroker` use the cost model per leg but have never been compared to a broker contract note (costs are UNVERIFIED, D-010).
- No notification reaches a human: alerts are lines in state/ALERTS.md and the report's `notify` list. If nobody reads them, a failure is recorded but not acted on.
- The strategy plug-in interface (`Plan`) has never carried a real strategy (D-020).
- Broker API behaviour (order rejects, partial fills, session expiry) cannot be tested: no broker is connected (D-008).
- S2's `multi_spread.py` expiry construction has not been audited for the D-001 bug.
