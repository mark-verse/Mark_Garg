"""ORB rules on hand-made days (test inputs, NOT market data). Each test is a case from TRIALS.md S8 / its amendment."""
import yaml, pytest
from src.backtest import orb

R = yaml.safe_load(open("config/costs.yaml"))


def day(overrides=None, base=100.0):
    """360 flat bars at `base`; first 15 bars span 99.5..100.5 (range 1%). overrides: {idx: (o,h,l,c)}."""
    bars = [(base, base + 0.5, base - 0.5, base)] * 15 + [(base, base + 0.1, base - 0.1, base)] * 345   # tight after the range
    for i, b in (overrides or {}).items(): bars[i] = b
    return bars


def breakout_up(extra=None):
    """Candle 15..19 closes at 101 (> range high 100.5): long signal, entry at bar 20 open."""
    o = {19: (100.4, 101.2, 100.4, 101.0), 20: (101.0, 101.2, 100.9, 101.1)}; o.update(extra or {})
    return day(o)


def test_long_breakout_exits_at_1514_close_when_no_stop():
    p, why = orb.plan_day(breakout_up(), 0.02, slip=0.0)
    assert why is None and p.side == 1 and p.entry_idx == 20 and p.entry_px == 101.0 and p.stop_px == 99.5
    assert p.exit_reason == "time" and p.exit_idx == 359 and p.exit_px == 100.0   # flat bars close at 100


def test_stop_is_other_side_of_range_and_hit_first_within_bar():
    p, _ = orb.plan_day(breakout_up({30: (101.0, 103.0, 99.0, 102.0)}), 0.02, slip=0.0)   # bar touches both a big high and the stop
    assert p.exit_reason == "stop" and p.exit_px == 99.5 and p.exit_idx == 30


def test_gap_through_stop_exits_at_open_not_at_stop():
    p, _ = orb.plan_day(breakout_up({40: (98.0, 98.5, 97.0, 97.5)}), 0.02, slip=0.0)
    assert p.exit_reason == "gap_stop" and p.exit_px == 98.0


def test_short_breakout_mirror():
    d = day({19: (99.6, 99.6, 98.8, 99.0), 20: (99.0, 99.1, 98.9, 99.0)})
    p, _ = orb.plan_day(d, 0.02, slip=0.0)
    assert p.side == -1 and p.stop_px == 100.5 and p.entry_px == 99.0


def test_wide_range_day_is_skipped_and_named():
    d = day({3: (100.0, 103.0, 97.0, 100.0)})            # 6% range
    assert orb.plan_day(d, 0.01, slip=0.0) == (None, "wide_range")


def test_no_signal_day_is_named_not_silent():
    assert orb.plan_day(day(), 0.02, slip=0.0) == (None, "no_signal")


def test_first_breakout_only_even_if_later_one_is_opposite():
    d = breakout_up({29: (98.0, 98.0, 97.0, 97.5)})      # stop hit at bar 29; a later opposite breakout must not create a 2nd trade
    p, _ = orb.plan_day(d, 0.02, slip=0.0)
    assert p.exit_idx <= 29 and p.side == 1


def test_signal_after_1445_is_not_traded_and_is_counted():
    d = day()
    for i in range(330, 335): d[i] = (100.0, 101.5, 100.0, 101.0)   # candle 330..334 closes above the range high -> entry idx 335 (> 14:44)
    assert orb.plan_day(d, 0.02, slip=0.0) == (None, "after_1445")


def test_partial_or_missing_minutes_day_is_unusable_never_filled():
    assert orb.plan_day(breakout_up()[:300], 0.02, slip=0.0) == (None, "bad_day")


def test_slippage_always_against_us():
    p, _ = orb.plan_day(breakout_up(), 0.02, slip=0.001)
    assert p.entry_px > 101.0 and p.exit_px < 100.0


def test_size_is_risk_over_stop_distance_capped_by_cash_and_zero_means_skip():
    p, _ = orb.plan_day(breakout_up(), 0.02, slip=0.0)               # stop distance 1.5
    assert orb.size(p, 500, 50_000) == 333 or orb.size(p, 500, 50_000) == int(50_000 // 101.0)   # 500/1.5=333 but cash allows 495 -> 333
    assert orb.size(p, 500, 50_000) == 333
    assert orb.size(p, 500, 10_000) == int(10_000 // 101.0)           # cash binds
    assert orb.size(p, 500, 50) == 0


def test_costs_charged_on_wins_and_losses_and_never_negative():
    p, _ = orb.plan_day(breakout_up(), 0.02, slip=0.0)
    s = orb.settle(p, 100, R)
    assert s["costs"] > 0 and s["net"] == pytest.approx(s["gross"] - s["costs"])
    q, _ = orb.plan_day(breakout_up({30: (101.0, 103.0, 99.0, 102.0)}), 0.02, slip=0.0)
    assert orb.settle(q, 100, R)["costs"] > 0 and orb.settle(q, 100, R)["gross"] < 0
