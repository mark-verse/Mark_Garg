"""EXPLORATORY (after the S16 unseen look, proves nothing): more slots for larger capital, and stocks + ETFs together. args: design|unseen"""
import sys
import numpy as np
from src.research import run_s14 as R, run_s16 as W
w = sys.argv[1]; f, lo, hi = W.WIN[w]; P = R.Panel(np.load(f)); T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]; yrs = len(T) / 248; K = range(0, 21, 2)
def go(sig, stop, cap, slots):
    R.CAP, R.SLOTS, R.SLOT, R.RISK, R.STOP = cap, slots, cap / 2 / slots, cap * .01, stop; W.OFF = 21 // slots if slots <= 21 else 1
    Q = [W.run(P, sig, stop, T, k) for k in K]; return Q, np.mean([q[1][-1] / cap - 1 for q in Q]), np.mean([W.dd(q[1], cap) for q in Q]), np.mean([sum(r["costs"] for r in q[0]) for q in Q]) / cap / yrs
for sig in W.SIG:
    for cap, slots in ((50_000, 3), (50_000, 5), (200_000, 5), (200_000, 10), (500_000, 10)):
        Q, a, d, c = go(sig, .10, cap, slots); print(f"{w} {sig}_10 capital {cap:7d} slots {slots:2d}: total {a:+6.1%} = {a / yrs:+.1%} of capital a year, daily drawdown {d:4.1f}%, costs {c:.1%} of capital a year", flush=True)
D, X = W.etf(f"{int(lo[:4]) - 1}-01-01", hi); i0 = next(i for i, d in enumerate(D) if d >= lo); assert D[i0:] == [P.D[t] for t in T]
E = X[i0:, [0, 2]] / X[i0, [0, 2]]
for sig in W.SIG:
    Q, *_ = go(sig, .10, 50_000, 3); s = np.mean([q[1] for q in Q], axis=0)
    for lab, amt in (("stocks only", (0, 0)), ("stocks + Rs 5,000 Nifty + Rs 5,000 gold", (5000, 5000))):
        eq = [q[1] + ((E - 1) * amt).sum(1) - (30 if amt[0] else 0) * 2 for q in Q]; print(f"{w} {sig}_10 {lab:42s} net {np.mean([e[-1] for e in eq]) - 50000:7.0f} daily drawdown {np.mean([W.dd(e, 50000) for e in eq]):.1f}%")
eq = 50000 + ((E - 1) * (12500, 12500)).sum(1); print(f"{w} half Nifty half gold Rs 25,000: net {eq[-1] - 50000:.0f} daily drawdown {W.dd(eq, 50000):.1f}%")
