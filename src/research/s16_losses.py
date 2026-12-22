"""Where the momentum losses come from (descriptive, all 21 start days pooled). args: design|unseen"""
import sys
import numpy as np
from src.research import run_s14 as R, run_s16 as W
w = sys.argv[1]; f, lo, hi = W.WIN[w]; P = R.Panel(np.load(f)); T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]
for sig, st in (("M126", .06), ("M126", .10), ("R126", .10)):
    r = [q for k in range(21) for q in W.run(P, sig, st, T, k)[0]]; tot = sum(q["net"] for q in r) / 21; print(f"{w} {sig} stop {st:.0%}: net per schedule {tot:.0f}, trades {len(r) / 21:.0f}")
    S = lambda q: q["why"] in ("stop", "gap_stop")
    def show(lab, g): print(f"    {lab:34s} {len(g) / len(r):4.0%} of trades, net {sum(q['net'] for q in g) / 21:8.0f}, average {np.mean([q['net'] for q in g]):6.0f}, losing {np.mean([q['net'] < 0 for q in g]):.0%}")
    show("stopped within 5 days", [q for q in r if S(q) and q["days"] <= 5]); show("stopped later", [q for q in r if S(q) and q["days"] > 5]); show("sold by the monthly rule", [q for q in r if q["why"] == "rule"])
    show("bought, Nifty above 200-day", [q for q in r if P.bull[q["t0"] - 1]]); show("bought, Nifty below 200-day", [q for q in r if not P.bull[q["t0"] - 1]])
    v = np.array([P.atr[q["t0"] - 1, q["j"]] / P.C[q["t0"] - 1, q["j"]] for q in r]); c = np.nanquantile(v, [1 / 3, 2 / 3])
    show(f"calm stocks (daily range < {c[0]:.1%})", [q for q, x in zip(r, v) if x < c[0]]); show(f"wild stocks (> {c[1]:.1%})", [q for q, x in zip(r, v) if x >= c[1]])
    n = sorted((q["net"] for q in W.run(P, sig, st, T, 0)[0]), reverse=True); print(f"    first schedule: best 5 of {len(n)} trades give {sum(n[:5]):.0f}; all the others {sum(n[5:]):.0f}")
