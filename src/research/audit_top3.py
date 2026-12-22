"""Hand check of every best-3 trade (all 21 start days, 2022-26) against the raw NSE daily files, plus the effect of splits the reader missed."""
import csv
from multiprocessing import Pool
import numpy as np
from src.research import run_s14 as R, run_s16 as W, stress_momentum as M
from src.research.audit_fills import masks
R.STOP = .10
# split/bonus records whose wording the reader could not turn into a ratio (confirmed by a matching price step)
MISSED = [("GREAVESCOT", "2010-11-24", 5), ("MANAPPURAM", "2011-06-09", 2), ("AVTNPL", "2012-06-07", 10), ("KSCL", "2014-01-27", 5), ("VIKASECO", "2014-03-27", 10), ("GRUH", "2014-06-09", 2), ("ATULAUTO", "2014-09-12", 2), ("LAOPALA", "2014-09-24", 5), ("CONCOR", "2018-06-26", 2)]
def raw(s, d):
    for r in csv.reader(open(f"data/raw/nse_pr/pd/{d}.txt", errors="replace")):
        if len(r) > 13 and r[2].strip() == s and r[1].strip() in ("EQ", "BE"): return float(r[5]), float(r[6]), float(r[7]), float(r[8]), float(r[9]) / 1e7
def job(a):
    w, fix, k = a; P, T, lk = PP[w, fix]; r, eq = W.run(P, "M126", .10, T, k, lock=lk if fix == "strict" else None); return w, fix, k, r, eq[-1] - 50000
PP = {}
def main():
    for w, (f, lo, hi) in M.SPAN.items():
        z = dict(np.load(f)); D = [str(x) for x in z["dates"]]; S = [str(x) for x in z["syms"]]; T = [t for t, d in enumerate(D) if lo <= d <= hi]; P = R.Panel(z); PP[w, "base"] = P, T, None; PP[w, "strict"] = P, T, masks(P)[1]
        z2 = {**z, "fac": z["fac"].copy()}
        for s, d, x in MISSED:
            if d in D and s in S: z2["fac"][D.index(d), S.index(s)] = x
        PP[w, "fixed"] = R.Panel(z2), T, None
    with Pool(4) as p: X = p.map(job, [(w, m, k) for w in M.SPAN for m in ("base", "fixed", "strict") for k in range(21)])
    for w in M.SPAN:
        for m in ("base", "fixed", "strict"):
            o = [(n, sorted((q["net"] for q in r), reverse=True)) for a, b, k, r, n in X if a == w and b == m]; print(f"{w:8s} {m:7s} average {np.mean([n for n, _ in o]):7.0f} worst start {min(n for n, _ in o):7.0f} up {sum(n > 0 for n, _ in o)}/21 | without best 3 {np.mean([sum(v[3:]) for _, v in o]):7.0f} | without best 3 AND worst 3 {np.mean([sum(v[3:-3]) for _, v in o]):7.0f}")
    P, T, _ = PP["last5", "base"]; dn, up = masks(P)[1]; U = {}
    for a, b, k, r, n in X:
        if (a, b) == ("last5", "base"):
            for q in sorted(r, key=lambda q: -q["net"])[:3]: U.setdefault((q["sym"], P.D[q["t0"]], q["d1"]), [q, 0])[1] += 1
    print(len(U), "distinct best-3 trades"); bad = 0
    for (s, a, b), (q, n) in sorted(U.items()):
        x, y = raw(s, a), raw(s, b); j = q["j"]; fb, fs = P.cf[q["t0"], j], P.cf[q["t1"], j]; px = x[0]; sell = q["px"] / fs; okb = abs(P.O[q["t0"], j] / fb - x[0]) < .006; oks = abs(sell - (y[3] if q["why"] == "end" else y[0])) < .006; lock = bool(up[q["t0"], j] or dn[q["t1"], j]); bad += not (okb and oks) or lock
        print(f"  {s:11s} buy {a} {px:8.2f} sell {b} {sell:8.2f} {'STILL OPEN' if q['why'] == 'end' else q['why']:10s} net {q['net']:6.0f} x{n} | NSE file agrees buy {okb} sell {oks} | locked on either day {lock} | turnover crore {x[4]:.0f}/{y[4]:.0f}")
    print("problems:", bad); op = [[q["net"] for q in r if q["why"] == "end"] for a, b, k, r, n in X if (a, b) == ("last5", "base")]; print(f"profit still open (not sold) on 2026-12-18: average {np.mean([sum(o) for o in op]):.0f} per start day")
if __name__ == "__main__": main()
