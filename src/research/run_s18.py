"""S18: the locked momentum rules plus the watch-list exclusion, lists as published on each day. python -m src.research.run_s18"""
import csv, glob, os
from collections import Counter
from multiprocessing import Pool
import numpy as np
from src.research import daily_panel as d, paper_m126 as F, run_s14 as R, run_s16 as W
def blocked(P, asm=True, band=True):
    """day x stock: ineligible by the list dated that day (or the latest earlier one)."""
    M, ix, rn = np.zeros(P.U.shape, bool), {str(s): j for j, s in enumerate(P.S)}, d.renames(); have = {os.path.basename(f)[:10]: f for f in glob.glob("data/raw/watch/*.csv")}
    for t, day in enumerate(P.D):
        if day not in have:
            if t and day > min(have): M[t] = M[t - 1]
            continue
        for r in csv.reader(open(have[day])):
            j = ix.get(d.canon(r[0], day, rn))
            if j is not None and ((band and r[1] in ("2", "5", "10")) or (asm and any(x not in ("", "100", "-", "NA") for x in r[2:5]))): M[t, j] = True
    return M
def job(a): n, lo, k = a; F.setup(); T = [t for t, x in enumerate(PP[n].D) if lo <= x <= "2026-12-18"]; r, eq = W.run(PP[n], "M126", .10, T, k, lock=LK); pk = np.maximum.accumulate(np.r_[5e4, eq])[1:]; return n, lo, k, r, eq[-1] - 5e4, (pk - eq).max(), ((pk - eq) / pk).max() * 100, {y: eq[max(i for i, t in enumerate(T) if PP[n].D[t][:4] == y)] for y in sorted({PP[n].D[t][:4] for t in T})}
def main():
    global PP, LK
    import copy
    P = R.Panel(np.load("data/raw/daily_panel.npz")); LK = F.locks(P); B = blocked(P); Q = copy.copy(P); Q.U = P.U & ~B; PP = {"without": P, "with": Q}
    for y in range(2020, 2027): i = [t for t, x in enumerate(P.D) if x[:4] == str(y)]; print(y, f"of the 100 eligible stocks, excluded on an average day: {(P.U[i] & B[i]).sum(1).mean():.1f}")
    with Pool(3) as p: X = p.map(job, [(n, lo, k) for lo in ("2022-01-01", "2025-01-01") for n in PP for k in range(21)])
    for lo in ("2022-01-01", "2025-01-01"):
        for n in PP:
            o = [x for x in X if x[:2] == (n, lo)]; v = [x[4] for x in o]; ys = list(o[0][7]); yr = {y: np.mean([x[7][y] - (x[7][ys[i - 1]] if i else 5e4) for x in o]) for i, y in enumerate(ys)}
            print(f"{lo}.. {n:8s} net average {np.mean(v):6.0f} worst {min(v):6.0f} best {max(v):6.0f} up {sum(a > 0 for a in v)}/21 | drop average {np.mean([x[5] for x in o]):6.0f} worst {max(x[5] for x in o):6.0f} ({max(x[6] for x in o):.1f}%) | worst trade {min(q['net'] for x in o for q in x[3]):.0f} | " + " ".join(f"{y}:{a:.0f}" for y, a in yr.items()))
    key = lambda n: Counter(); g = {n: Counter() for n in PP}
    for x in X:
        if x[1] == "2022-01-01":
            for q in x[3]: g[x[0]][q["sym"]] += q["net"] / 21
    df = {s: g["with"][s] - g["without"][s] for s in set(g["with"]) | set(g["without"])}; z = sorted(df.items(), key=lambda a: a[1]); print("largest losses of profit by stock:", [(s, round(v)) for s, v in z[:6]]); print("largest gains by stock:", [(s, round(v)) for s, v in z[-6:]])
if __name__ == "__main__": main()
