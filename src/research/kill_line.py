"""Before the paper trial of the frozen M126 version: where do the 25% stop line and the 8% limit sit, how much can a few months tell, what does a smaller size do? Strict circuit rule everywhere. Nothing is selected."""
from multiprocessing import Pool
import numpy as np
from src.research import run_s14 as R, run_s16 as W, stress_momentum as M
from src.research.audit_fills import masks
PP = {}; SIZES = (5000, 4000, 3000, 2500, 2000, 1500, 1250, 1000)
def job(a):
    w, slot, k = a; P, T, lk = PP[w]; R.SLOT = slot; r, eq = W.run(P, "M126", .10, T, k, lock=lk); return w, slot, k, r, eq
def main():
    for w, (f, lo, hi) in M.SPAN.items(): P = R.Panel(np.load(f)); PP[w] = P, [t for t in range(len(P.D)) if lo <= P.D[t] <= hi], masks(P)[1]
    with Pool(4) as p: X = p.map(job, [(w, s, k) for w in M.SPAN for s in SIZES for k in range(21)], chunksize=4)
    pk = lambda e: np.maximum.accumulate(np.r_[50000, e])[1:]
    print("position size | per window: average net, worst drop Rs, worst drop %, start days inside 8%, trades")
    for s in SIZES:
        print(f"Rs {s:5d}", " | ".join(f"{w}: {np.mean([e[-1] - 5e4 for e in E]):7.0f} {max((pk(e) - e).max() for e in E):6.0f} {max(((pk(e) - e) / pk(e)).max() for e in E):6.1%} {sum(((pk(e) - e) / pk(e)).max() <= .08 for e in E):2d}/21 {n:4.0f}" for w in M.SPAN for E, n in [([e for a, b, k, r, e in X if (a, b) == (w, s)], np.mean([len(r) for a, b, k, r, e in X if (a, b) == (w, s)]))]))
    B = [e for a, b, k, r, e in X if b == 5000]
    for m in (63, 126, 252):
        d = np.concatenate([np.r_[e, ][m:] - e[:-m] for e in B]); q = [max((np.maximum.accumulate(e[i:i + m]) - e[i:i + m]).max() for i in range(0, len(e) - m, 21)) for e in B]
        v = [(np.maximum.accumulate(e[i:i + m]) - e[i:i + m]).max() for e in B for i in range(0, len(e) - m, 21)]; print(f"any {m} sessions: result 5th pct {np.percentile(d, 5):.0f} median {np.median(d):.0f} 95th {np.percentile(d, 95):.0f}, losing {np.mean(d < 0):.0%}; largest fall inside the period: median {np.median(v):.0f} worst {max(v):.0f}; falls of Rs 12,500 or more: {np.mean(np.array(v) >= 12500):.1%}, of Rs 4,000 or more: {np.mean(np.array(v) >= 4000):.0%}")
    F = [next((i for i, (p, x) in enumerate(zip(pk(e), e)) if (p - x) / p >= .08), None) for e in B]; print(f"start days that broke 8% at some point: {sum(f is not None for f in F)}/{len(F)}, first time after a median of {np.median([f for f in F if f is not None]):.0f} sessions, earliest {min(f for f in F if f is not None)}")
    print("start days that broke 25%:", sum(((pk(e) - e) / pk(e)).max() >= .25 for e in B), "of", len(B), "| trades per year", np.mean([len(r) for a, b, k, r, e in X if b == 5000]) / 5)
if __name__ == "__main__": main()
