"""Is the top-5 result a weak edge or small-account friction? Same rules with 10x the money, results divided by 10."""
import sys
from multiprocessing import Pool
import numpy as np
from src.research import run_s14 as R, run_s16 as W, stress_momentum as M
def job(a):
    lab, sl, slot, off, x = a; R.CAP, R.RISK, R.SLOTS, R.SLOT, R.STOP, W.OFF = 50000. * x, 500. * x, sl, slot * x, .10, off; W.rank = M.rank_with(126, 5, 20); o = []; un = tot = 0
    for k in range(21):
        r, eq = W.run(P, "M126", .10, T, k); pk = np.maximum.accumulate(np.r_[R.CAP, eq])[1:]; o.append(((eq[-1] - R.CAP) / x, (pk - eq).max() / x, sum(q["costs"] for q in r) / x))
    for t in T[::21]:
        for j in W.rank(P, "M126", t)[:sl]: tot += 1; un += P.C[t, j] / P.cf[t, j] > slot * x
    return f"{lab:34s} account Rs {50000 * x:7.0f}: average {np.mean([v[0] for v in o]):7.0f} worst {min(v[0] for v in o):7.0f} up {sum(v[0] > 0 for v in o)}/21 drop {np.mean([v[1] for v in o]):6.0f} charges {np.mean([v[2] for v in o]):5.0f} | top picks costing more than one slot: {un / tot:.0%}"
w = sys.argv[1]; f, lo, hi = M.SPAN[w]; P = R.Panel(np.load(f)); T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]; print("==", w, "(all rupees per Rs 50,000)")
with Pool(4) as p:
    for l in p.imap(job, [(a, s, v, o, x) for x in (1, 10) for a, s, v, o in (("top 3, Rs 5,000 each", 3, 5000, 7), ("top 5, Rs 3,000 each", 5, 3000, 4))]): print(l)
