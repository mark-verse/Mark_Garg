"""Pre-trade gate: entries are cautious (unknown blocks), exits are permissive. Inputs synthetic."""
import datetime as dt
from src.core.clock import IST
from src.core.tri import Check, Tri
from src.risk.gate import EntryRequest, evaluate_entry, evaluate_exit

REG = {"S9": {"status": "PAPER"}, "S1": {"status": "REJECTED"}}
GOOD_NOW = dt.datetime(2026, 12, 15, 10, 30, tzinfo=IST)


def good(**kw):
    base = dict(strategy_id="S9", mode="PAPER", now=GOOD_NOW, day_state="TRADING", kill_switch=False, capital=1_000_000, max_loss_per_lot=4000,
                lots=2, open_positions=0, day_pnl=0.0, week_pnl=0.0, equity=1_000_000, peak_equity=1_000_000, losses_in_row_today=0,
                stop_loss=100.0, naked_short=False, spread_pct_of_premium=0.02, margin_used_pct=0.2, same_view_open=False,
                underlying_in_fo_ban=False, event_risk_ok=True, regime="RANGE", registry=REG,
                signals=[Check("a", Tri.YES, "", "vol"), Check("b", Tri.YES, "", "oi")])
    base.update(kw); return EntryRequest(**base)


def test_fully_evidenced_request_is_allowed():
    d = evaluate_entry(good()); assert d.allow, (d.blocked_by, d.unknown)


def test_empty_request_is_blocked_and_says_why():
    d = evaluate_entry(EntryRequest("S9", "PAPER", GOOD_NOW))
    assert not d.allow and "capital_known" in d.unknown and "kill_switch" in d.unknown


def test_every_single_guard_blocks_on_its_own():
    cases = {"kill_switch": dict(kill_switch=True), "trading_day": dict(day_state="CLOSED"), "time_window": dict(now=GOOD_NOW.replace(hour=14, minute=50)),
             "strategy_status": dict(strategy_id="S1"), "regime": dict(regime="UNKNOWN"), "stop_loss_defined": dict(stop_loss=None),
             "no_naked_short": dict(naked_short=True), "liquidity_spread": dict(spread_pct_of_premium=0.5), "margin_used": dict(margin_used_pct=0.6),
             "distinct_view": dict(same_view_open=True), "size_within_1pct_risk": dict(lots=99), "risk_halts": dict(day_pnl=-30_000),
             "not_in_fo_ban": dict(underlying_in_fo_ban=True), "event_risk": dict(event_risk_ok=False), "confirmation": dict(signals=[Check("a", Tri.YES, "", "vol")])}
    for name, kw in cases.items():
        d = evaluate_entry(good(**kw)); assert not d.allow and (name in d.blocked_by + d.unknown), name


def test_every_missing_input_is_unknown_and_blocks_not_assumed_ok():
    for field in ("kill_switch", "capital", "stop_loss", "naked_short", "spread_pct_of_premium", "margin_used_pct", "same_view_open",
                  "underlying_in_fo_ban", "event_risk_ok", "open_positions", "day_pnl"):
        d = evaluate_entry(good(**{field: None})); assert not d.allow and d.unknown, field


def test_unknown_calendar_day_blocks():
    assert not evaluate_entry(good(day_state="UNKNOWN")).allow


def test_live_mode_needs_broker_session_and_live_status():
    reg = {"S9": {"status": "LIVE_CANDIDATE"}}
    assert not evaluate_entry(good(mode="LIVE", registry=reg)).allow
    assert evaluate_entry(good(mode="LIVE", registry=reg, broker_session_ok=True)).allow


def test_strategy_not_in_registry_is_blocked():
    assert not evaluate_entry(good(strategy_id="S404")).allow


def test_exit_is_never_blocked_by_missing_information():
    assert evaluate_exit().allow


def test_naive_datetime_is_rejected_not_guessed():
    import pytest
    with pytest.raises(ValueError): evaluate_entry(good(now=dt.datetime(2026, 12, 15, 10, 30)))
