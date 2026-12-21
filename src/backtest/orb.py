"""Opening Range Breakout, one stock-day at a time. Pure functions, no I/O. Rules fixed in backtests/TRIALS.md S8 (+ Amendment 1).
A day is 360 one-minute bars 09:15..15:14 as tuples (open, high, low, close); index 0 = 09:15, index 359 = 15:14.
Stage-A/B code (cash, 3-position cap, halts) lives in orb_portfolio.py; this module only decides WHAT would be traded and at what prices."""
from __future__ import annotations
from dataclasses import dataclass
from src.core.costs import equity_intraday_charges

N_BARS = 360                 # 09:15..15:14 inclusive
RANGE_BARS = 15              # 09:15..09:29
CANDLE = 5                   # minutes per breakout candle (GUESS; TRIALS S8)
LAST_ENTRY_IDX = 329         # bar 14:44 = 09:15 + 329 min; entries must start before 14:45 (PROMPT §6)
SLIP = 0.0003                # 0.03% against us per fill (GUESS)


@dataclass
class Plan:
    """What the rule would trade, independent of capital. All prices in INR per share."""
    side: int                # +1 long, -1 short
    entry_idx: int
    entry_px: float          # after slippage
    stop_px: float
    stop_dist: float
    exit_idx: int
    exit_px: float           # after slippage
    exit_reason: str         # 'stop' | 'gap_stop' | 'time'
    range_pct: float


def plan_day(bars: list[tuple], max_range_pct: float, slip: float = SLIP):
    """Returns (Plan | None, skip_reason | None). skip_reason in: bad_day, wide_range, no_signal, after_1445."""
    if len(bars) != N_BARS: return None, "bad_day"
    hi = max(b[1] for b in bars[:RANGE_BARS]); lo = min(b[2] for b in bars[:RANGE_BARS]); o0 = bars[0][0]
    if o0 <= 0 or hi < lo: return None, "bad_day"
    rp = (hi - lo) / o0
    if rp > max_range_pct: return None, "wide_range"
    sig = None
    for s in range(RANGE_BARS, N_BARS - CANDLE + 1, CANDLE):          # candle = bars s..s+4, closes with bar s+4
        c = bars[s + CANDLE - 1][3]
        if c > hi: sig = (+1, s + CANDLE); break
        if c < lo: sig = (-1, s + CANDLE); break
    if sig is None: return None, "no_signal"
    side, ei = sig
    if ei > LAST_ENTRY_IDX or ei >= N_BARS: return None, "after_1445"
    raw = bars[ei][0]
    entry = raw * (1 + slip) if side > 0 else raw * (1 - slip)
    stop = lo if side > 0 else hi
    dist = (entry - stop) if side > 0 else (stop - entry)
    if dist <= 0: return None, "no_signal"                              # entry already beyond the stop: unusable, counted
    for i in range(ei, N_BARS):
        o, h, l, c = bars[i]
        if side > 0:
            if o <= stop: return Plan(side, ei, entry, stop, dist, i, o * (1 - slip), "gap_stop", rp), None
            if l <= stop: return Plan(side, ei, entry, stop, dist, i, stop * (1 - slip), "stop", rp), None   # stop assumed hit first inside a bar
        else:
            if o >= stop: return Plan(side, ei, entry, stop, dist, i, o * (1 + slip), "gap_stop", rp), None
            if h >= stop: return Plan(side, ei, entry, stop, dist, i, stop * (1 + slip), "stop", rp), None
    last = bars[N_BARS - 1][3]                                          # close of the 15:14 bar stands in for the 15:15 exit (Amendment 1)
    return Plan(side, ei, entry, stop, dist, N_BARS - 1, last * (1 - slip) if side > 0 else last * (1 + slip), "time", rp), None


def size(plan: Plan, risk_inr: float, cash: float) -> int:
    """qty = floor(risk / stop distance), capped by cash (no leverage). 0 means skip."""
    q = int(risk_inr // plan.stop_dist)
    return max(0, min(q, int(cash // plan.entry_px)))


def settle(plan: Plan, qty: int, rates: dict) -> dict:
    """Gross and net P&L for qty shares; costs charged on BOTH legs of EVERY trade."""
    gross = (plan.exit_px - plan.entry_px) * qty * plan.side
    ent, ext = ("buy", "sell") if plan.side > 0 else ("sell", "buy")
    cost = equity_intraday_charges(ent, plan.entry_px, qty, rates)["total"] + equity_intraday_charges(ext, plan.exit_px, qty, rates)["total"]
    risk = plan.stop_dist * qty
    return dict(qty=qty, gross=gross, costs=cost, net=gross - cost, risk=risk, R=(gross - cost) / risk if risk else None)


def plan_at(bars: list[tuple], side: int, entry_idx: int, stop_dist: float, slip: float = SLIP):
    """RANDOM-ENTRY CONTROL: same exit machinery as plan_day but entered at a chosen bar and side with a given stop distance."""
    if len(bars) != N_BARS or not (RANGE_BARS + CANDLE <= entry_idx <= LAST_ENTRY_IDX): return None
    raw = bars[entry_idx][0]
    entry = raw * (1 + slip) if side > 0 else raw * (1 - slip)
    stop = entry - side * stop_dist
    for i in range(entry_idx, N_BARS):
        o, h, l, c = bars[i]
        if side > 0:
            if o <= stop: return Plan(side, entry_idx, entry, stop, stop_dist, i, o * (1 - slip), "gap_stop", 0.0)
            if l <= stop: return Plan(side, entry_idx, entry, stop, stop_dist, i, stop * (1 - slip), "stop", 0.0)
        else:
            if o >= stop: return Plan(side, entry_idx, entry, stop, stop_dist, i, o * (1 + slip), "gap_stop", 0.0)
            if h >= stop: return Plan(side, entry_idx, entry, stop, stop_dist, i, stop * (1 + slip), "stop", 0.0)
    last = bars[N_BARS - 1][3]
    return Plan(side, entry_idx, entry, stop, stop_dist, N_BARS - 1, last * (1 - slip) if side > 0 else last * (1 + slip), "time", 0.0)
