"""S17: the frozen momentum rules plus "hold only while the Nifty is above its 200-day average" (rules and pass rule fixed in backtests/TRIALS.md before the run). python -m src.research.run_s17"""
from multiprocessing import Pool
import numpy as np
from src.research import paper_m126 as F, run_s14 as R, run_s16 as W, stress_momentum as M
PP = {}
def job(a): w, on, k = a; F.setup(); P, T, lk = PP[w]; r, eq = W.run(P, "M126", .10, T, k, lock=lk, flat=~P.bull if on else None); pk = np.maximum.accumulate(np.r_[R.CAP, eq])[1:]; return w, on, k, r, eq, (pk - eq).max(), ((pk - eq) / pk).max() * 100
def main():
    for w, (f, lo, hi) in M.SPAN.items(): P = R.Panel(np.load(f)); PP[w] = P, [t for t in range(len(P.D)) if lo <= P.D[t] <= hi], F.locks(P)
    with Pool(4) as p: X = p.map(job, [(w, on, k) for w in M.SPAN for on in (0, 1) for k in range(21)])
    S = {}
    for w in ("2011-15", "2017-21", "last5"):
        P, T, _ = PP[w]; n = 15000 * (P.nifty[T[-1]] / P.nifty[T[0] - 1] - 1); print(f"\n{w}: Nifty on Rs 15,000 {n:.0f}; days below the 200-day average {1 - P.bull[T].mean():.0%}, switches {int(np.abs(np.diff(P.bull[T].astype(int))).sum())}")
        for on in (0, 1):
            o = [x for x in X if x[:2] == (w, on)]; v = [x[4][-1] - 5e4 for x in o]; S[w, on] = np.mean(v), np.mean([x[5] for x in o]), n; yr = {}
            for x in o:
                last = 5e4
                for y in sorted({P.D[t][:4] for t in T}): e = x[4][max(i for i, t in enumerate(T) if P.D[t][:4] == y)]; yr.setdefault(y, []).append(e - last); last = e
            print(f"  {'WITH filter' if on else 'without    '} net average {np.mean(v):7.0f} worst {min(v):7.0f} best {max(v):7.0f} up {sum(a > 0 for a in v):2d}/21 | drop average {np.mean([x[5] for x in o]):6.0f} ({np.mean([x[6] for x in o]):.1f}%) worst {max(x[5] for x in o):6.0f} ({max(x[6] for x in o):.1f}%) | trades {np.mean([len(x[3]) for x in o]):.0f} costs {np.mean([sum(q['costs'] for q in x[3]) for x in o]):.0f} | " + " ".join(f"{y}:{np.mean(a):.0f}" for y, a in yr.items()))
    old = ("2011-15", "2017-21"); d0, d1 = (np.mean([S[w, on][1] for w in old]) for on in (0, 1)); g, n = sum(S[w, 1][0] for w in old), sum(S[w, 1][2] for w in old)
    print(f"\nPASS RULE, older period: (1) average drop {d0:.0f} -> {d1:.0f} = {d1 / d0 - 1:+.0%}, needs -50% or more: {'PASS' if d1 <= d0 / 2 else 'FAIL'} | (2) profit with filter {g:.0f} vs Nifty {n:.0f}: {'PASS' if g > n else 'FAIL'}")
if __name__ == "__main__": main()
