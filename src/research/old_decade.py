"""The locked M126_10 rules in one unbroken run 2011-2021, 21 start days, strict circuits, all costs. Needs the panel built with PANEL_FROM=2010-01-01 PANEL_TO=2021-12-31. python -m src.research.old_decade"""
from multiprocessing import Pool
import numpy as np
from src.research import paper_m126 as F, run_s14 as R, run_s16 as W
def job(a): lo, k = a; F.setup(); TT = [t for t in T if P.D[t] >= lo]; r, eq = W.run(P, "M126", .10, TT, k, lock=LK); return lo, k, r, eq, TT
def fall(e): pk = np.maximum.accumulate(e); d = pk - e; i = int(d.argmax()); return d[i], (d / pk).max() * 100, int(np.argmax(e[:i + 1])), i
def main():
    global P, T, LK
    P = R.Panel(np.load("data/raw/daily_panel_decade.npz")); T = [t for t, d in enumerate(P.D) if "2011-01-01" <= d <= "2021-12-31"]; LK = F.locks(P); nf = P.nifty; print("sessions", len(T), "without a Nifty close", int(np.isnan(nf[T]).sum()))
    with Pool(2) as p: X = p.map(job, [("2011-01-01", k) for k in range(21)] + [("2016-01-01", k) for k in range(21)])
    B = [x for x in X if x[0] == "2011-01-01"]; v = [x[3][-1] - 5e4 for x in B]; f = [fall(np.r_[5e4, x[3]]) for x in B]; n0 = nf[T[0] - 1]; e = 15000 * nf[T] / n0; nd = fall(np.r_[15000, e]); q = [a for x in B for a in x[2]]
    print(f"2011-2021 net average {np.mean(v):.0f} worst {min(v):.0f} best {max(v):.0f} profitable {sum(a > 0 for a in v)}/21 | Nifty on Rs 15,000 {e[-1] - 15000:.0f} | above Nifty in {sum(a > e[-1] - 15000 for a in v)}/21")
    w = max(range(21), key=lambda i: f[i][0]); print(f"drop average {np.mean([a[0] for a in f]):.0f} ({np.mean([a[1] for a in f]):.1f}%) worst {f[w][0]:.0f} ({max(a[1] for a in f):.1f}%) {P.D[T[max(f[w][2] - 1, 0)]]}..{P.D[T[f[w][3] - 1]]} | Nifty on Rs 15,000 {nd[0]:.0f} ({nd[1]:.1f}% of its own value), {P.D[T[nd[2] - 1]]}..{P.D[T[nd[3] - 1]]}")
    x = np.array([a["net"] for a in q]); print(f"trades per run {len(q) / 21:.0f}, win rate {np.mean(x > 0):.0%}, profit factor {x[x > 0].sum() / -x[x < 0].sum():.2f}, without best 3 {np.mean([sum(sorted(a['net'] for a in b[2])[:-3]) for b in B]):.0f}, random stocks {np.mean([R.control(P, b[2], 200, seed=b[1])[1] for b in B[:7]]):.0f} (7 start days)")
    last = [5e4] * 21; p0 = n0
    for y in range(2011, 2022):
        i = max(i for i, t in enumerate(T) if P.D[t][:4] == str(y)); g = [b[3][i] - l for b, l in zip(B, last)]; last = [b[3][i] for b in B]; print(f"  {y}: average {np.mean(g):6.0f} worst {min(g):6.0f} best {max(g):6.0f} up {sum(a > 0 for a in g):2d}/21 | Nifty {nf[T[i]] / p0 - 1:+6.1%} = {15000 * (nf[T[i]] / p0 - 1):6.0f} on a fresh Rs 15,000"); p0 = nf[T[i]]
    C = [x for x in X if x[0] == "2016-01-01"]; i = max(i for i, t in enumerate(C[0][4]) if P.D[t][:4] == "2016"); g = [c[3][i] - 5e4 for c in C]; print(f"2016 started fresh: average {np.mean(g):.0f} worst {min(g):.0f} best {max(g):.0f} up {sum(a > 0 for a in g)}/21, drop average {np.mean([fall(np.r_[5e4, c[3][:i + 1]])[0] for c in C]):.0f}")
if __name__ == "__main__": main()
