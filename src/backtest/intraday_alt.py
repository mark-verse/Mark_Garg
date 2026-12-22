"""S9 gap fade and S10 open=low/high, one stock-day at a time. Pure functions. Rules fixed in backtests/TRIALS.md (S9/S10 PRE-REGISTRATION).
Same day format as orb.py: 360 one-minute bars (open, high, low, close), index 0 = 09:15, 359 = 15:14. Returns orb.Plan so orb.size/settle/orb_portfolio are reused."""
from __future__ import annotations
from src.backtest.orb import Plan, N_BARS, SLIP

GAP_ENTRY_IDX = 6            # 09:21 bar (after the 09:15-09:20 no-entry window)
GAP_STOP_FRAC = 0.5          # stop = 0.5 x |gap| beyond entry
OE_BARS, OE_ENTRY_IDX, OE_STOP_PCT = 10, 10, 0.005   # first 10 bars, entry 09:25 bar, stop 0.5% of entry


CLEAN_RATIOS = (1.25, 4 / 3, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 10.0)      # price falls by 1/k after a split or bonus (prev_close / open)
CA_TOL, CA_MIN_JUMP = 0.015, 0.10


def looks_like_corporate_action(prev_close, open_px):
    """True if the overnight jump is >=10% AND matches a clean split/bonus ratio within 1.5% (either direction for consolidations).
    Conservative: a real crash that happens to match is excluded too (counted as ca_suspect). Needs both prices > 0."""
    if not prev_close or prev_close <= 0 or open_px <= 0 or abs(open_px / prev_close - 1) < CA_MIN_JUMP: return False
    r = prev_close / open_px
    return any(abs(r / k - 1) <= CA_TOL or abs((1 / r) / k - 1) <= CA_TOL for k in CLEAN_RATIOS)


def _run(bars, side, ei, stop, target, slip, tag):
    raw = bars[ei][0]
    entry = raw * (1 + slip) if side > 0 else raw * (1 - slip)
    dist = (entry - stop) if side > 0 else (stop - entry)
    if dist <= 0: return None, "no_signal"
    if target is not None and ((side > 0 and entry >= target) or (side < 0 and entry <= target)): return None, "past_target"
    for i in range(ei, N_BARS):
        o, h, l, c = bars[i]
        if side > 0:
            if o <= stop: return Plan(side, ei, entry, stop, dist, i, o * (1 - slip), "gap_stop", tag), None
            if l <= stop: return Plan(side, ei, entry, stop, dist, i, stop * (1 - slip), "stop", tag), None
            if target is not None:
                if o >= target: return Plan(side, ei, entry, stop, dist, i, o * (1 - slip), "target", tag), None
                if h >= target: return Plan(side, ei, entry, stop, dist, i, target * (1 - slip), "target", tag), None
        else:
            if o >= stop: return Plan(side, ei, entry, stop, dist, i, o * (1 + slip), "gap_stop", tag), None
            if h >= stop: return Plan(side, ei, entry, stop, dist, i, stop * (1 + slip), "stop", tag), None
            if target is not None:
                if o <= target: return Plan(side, ei, entry, stop, dist, i, o * (1 + slip), "target", tag), None
                if l <= target: return Plan(side, ei, entry, stop, dist, i, target * (1 + slip), "target", tag), None
    last = bars[N_BARS - 1][3]
    return Plan(side, ei, entry, stop, dist, N_BARS - 1, last * (1 - slip) if side > 0 else last * (1 + slip), "time", tag), None


def plan_gap_fade(bars, prev_close, G, slip=SLIP, sides="both", stop_frac=GAP_STOP_FRAC, target_frac=1.0):
    """Fade the opening gap if |gap| >= G. sides: 'both' | 'long' (fade gap-downs only) | 'short' (fade gap-ups only).
    Stop = entry -/+ stop_frac x |open - prev close|. Target = open moved target_frac of the way back to prev close (1.0 = prev close).
    Defaults reproduce S9 exactly. Returns (Plan|None, skip_reason|None)."""
    if len(bars) != N_BARS: return None, "bad_day"
    if not prev_close or prev_close <= 0: return None, "no_prev"
    o0 = bars[0][0]; gap = o0 / prev_close - 1
    if looks_like_corporate_action(prev_close, o0): return None, "ca_suspect"
    if abs(gap) < G: return None, "no_gap"
    side = -1 if gap > 0 else 1
    if (sides == "long" and side < 0) or (sides == "short" and side > 0): return None, "side_filtered"
    raw = bars[GAP_ENTRY_IDX][0]
    entry = raw * (1 + slip) if side > 0 else raw * (1 - slip)
    stop = entry - side * stop_frac * abs(o0 - prev_close)
    target = o0 + side * target_frac * abs(o0 - prev_close)                       # side=+1 (gap down): target above the open
    return _run(bars, side, GAP_ENTRY_IDX, stop, target, slip, -abs(gap))


def plan_open_extreme(bars, slip=SLIP):
    """Open == low (long) or open == high (short) over the first 10 bars; entry at the 09:25 bar; 0.5% stop; exit at the close of the 15:14 bar."""
    if len(bars) != N_BARS: return None, "bad_day"
    o0 = bars[0][0]; hi = max(b[1] for b in bars[:OE_BARS]); lo = min(b[2] for b in bars[:OE_BARS])
    if lo == o0 and hi > o0: side = 1
    elif hi == o0 and lo < o0: side = -1
    else: return None, "no_signal"
    raw = bars[OE_ENTRY_IDX][0]
    entry = raw * (1 + slip) if side > 0 else raw * (1 - slip)
    stop = entry * (1 - side * OE_STOP_PCT)
    return _run(bars, side, OE_ENTRY_IDX, stop, None, slip, 0.0)
