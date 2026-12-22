"""S9/S10 plan logic on synthetic stock-days (test inputs, not market data)."""
from src.backtest import intraday_alt as ia
from src.backtest.orb import N_BARS


def flat(px=100.0, n=N_BARS): return [(px, px + 0.1, px - 0.1, px)] * n


def calm(px=100.0, n=N_BARS): return [(px, px, px, px)] * n        # every bar exactly at px: open==low==high


def test_gap_up_is_faded_short_and_hits_target_at_prev_close():
    bars = flat(102.0); bars[30] = (102.0, 102.0, 99.9, 100.2)         # open 102 vs prev close 100 => +2% gap, price falls to target 100
    p, why = ia.plan_gap_fade(bars, 100.0, 0.01, slip=0.0)
    assert p and p.side == -1 and p.exit_reason == "target" and abs(p.exit_px - 100.0) < 1e-9 and why is None


def test_gap_below_threshold_or_no_prev_is_skipped():
    assert ia.plan_gap_fade(flat(100.5), 100.0, 0.01)[1] == "no_gap"
    assert ia.plan_gap_fade(flat(102.0), None, 0.01)[1] == "no_prev"


def test_gap_fade_stop_when_gap_extends():
    bars = flat(102.0); bars[20] = (102.0, 104.0, 101.9, 103.9)        # gap up keeps going: stop = entry + 0.5 x 2 = ~103
    p, _ = ia.plan_gap_fade(bars, 100.0, 0.01, slip=0.0)
    assert p and p.exit_reason in ("stop", "gap_stop") and p.exit_px >= 103.0 - 1e-9


def test_open_low_goes_long_and_open_high_goes_short():
    up = calm(100.0); up[3] = (100.0, 100.6, 100.0, 100.5)
    p, _ = ia.plan_open_extreme(up, slip=0.0); assert p and p.side == 1 and p.entry_idx == 10
    dn = calm(100.0); dn[3] = (100.0, 100.0, 99.4, 99.5)
    p, _ = ia.plan_open_extreme(dn, slip=0.0); assert p and p.side == -1
    assert ia.plan_open_extreme(calm(100.0), slip=0.0)[1] == "no_signal"          # perfectly flat: no direction => skipped


def test_open_extreme_stop_is_half_percent_and_bad_day_rejected():
    up = calm(100.0); up[3] = (100.0, 100.6, 100.0, 100.5); up[40] = (100.0, 100.0, 99.0, 99.2)
    p, _ = ia.plan_open_extreme(up, slip=0.0); assert p.exit_reason == "stop" and abs(p.stop_dist - 0.5) < 0.2
    assert ia.plan_open_extreme(flat(100.0, 100))[1] == "bad_day"


def test_clean_split_ratio_is_flagged_and_real_gaps_are_not():
    assert ia.looks_like_corporate_action(100.0, 50.0)          # 2:1 split / 1:1 bonus
    assert ia.looks_like_corporate_action(100.0, 20.2)          # 5:1 within tolerance
    assert ia.looks_like_corporate_action(100.0, 1000.0)        # 1:10 consolidation
    assert not ia.looks_like_corporate_action(100.0, 97.0)      # ordinary 3% gap
    assert not ia.looks_like_corporate_action(100.0, 88.0)      # 12% real gap, no clean ratio
    p, why = ia.plan_gap_fade(flat(50.0), 100.0, 0.01)
    assert p is None and why == "ca_suspect"


def test_gap_fade_side_filter_and_target_fraction():
    up = flat(102.0)                                              # gap up +2% => short side
    assert ia.plan_gap_fade(up, 100.0, 0.01, sides="long")[1] == "side_filtered"
    assert ia.plan_gap_fade(up, 100.0, 0.01, sides="short")[0] is not None
    dn = flat(98.0)                                               # gap down => long side
    assert ia.plan_gap_fade(dn, 100.0, 0.01, sides="short")[1] == "side_filtered"
    half = flat(102.0); half[30] = (102.0, 102.0, 100.9, 101.0)   # price falls to 101 = half the way back to 100
    p, _ = ia.plan_gap_fade(half, 100.0, 0.01, slip=0.0, target_frac=0.5)
    assert p and p.exit_reason == "target" and abs(p.exit_px - 101.0) < 1e-9
    wide = flat(102.0); wide[20] = (102.0, 102.9, 101.9, 102.8)   # stop multiple 1.0 => stop at entry+2 = 104, not hit; 0.5 => 103, not hit either
    p1, _ = ia.plan_gap_fade(wide, 100.0, 0.01, slip=0.0, stop_frac=1.0); assert p1 and abs(p1.stop_px - 104.0) < 1e-9
