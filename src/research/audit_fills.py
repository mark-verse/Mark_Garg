"""Four trader's questions on the momentum candidate (M126, 3 stocks, 10% stop): entry timing, stop fills, corporate actions, circuits."""
import glob, csv, os, re, sys
from collections import Counter, defaultdict
from multiprocessing import Pool
import numpy as np
from src.data import nse_events as E
from src.research import run_s14 as R, run_s16 as W, stress_momentum as M
R.STOP = .10
def masks(P):
    pc = np.vstack([np.full((1, P.C.shape[1]), np.nan), P.C[:-1]])
    with np.errstate(all="ignore"):
        r, one = P.C / pc - 1, P.H == P.L; band = np.zeros_like(one)
        for b in (.02, .05, .10, .20): band |= np.abs(np.abs(r) - b) < .0035
        dn, up = one & (r < 0), one & (r > 0); return (dn, up), (dn | (band & (r < 0) & (P.C <= P.L * 1.0005)), up | (band & (r > 0) & (P.O >= P.H * .9995)))
def job(a): n, k = a; r, eq = W.run(P, "M126", .10, T, k, lock=LK[n]); return n, k, r, eq
if __name__ == "__main__":
    w = sys.argv[1]; f, lo, hi = M.SPAN[w]; P = R.Panel(np.load(f)); T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]; real, strict = masks(P); LK = {"as reported": None, "one-price days cannot trade": real, "any close on a circuit band cannot trade": strict}
    with Pool(4) as p: X = p.map(job, [(n, k) for n in LK for k in range(21)])
    print(f"\n===== {w}"); B = [q for n, k, r, e in X if n == "as reported" for q in r]
    print("1 TIMING: trades bought before the day after a decision day:", sum((q["t0"] - 1 - T[0] - k - 7 * s) % 21 != 0 for n, k, r, e in X if n == "as reported" for q in r for s in [min(range(3), key=lambda s: (q["t0"] - 1 - T[0] - k - 7 * s) % 21)]), "of", len(B))
    hit = [q for q in B if q["why"] in ("stop", "gap_stop")]; g = [q for q in hit if q["why"] == "gap_stop"]; loss = lambda q: q["gross"] / q["buy"]
    print(f"2 STOPS: {len(hit)} stops, {len(g)} opened below the stop ({len(g) / len(hit):.0%}); filled at the real open: {sum(abs(q['px'] - P.O[q['t1'], q['j']]) < 1e-9 for q in g)}/{len(g)}; average loss at a normal stop {np.mean([loss(q) for q in hit if q['why'] == 'stop']):.1%}, at a gap {np.mean([loss(q) for q in g]):.1%}, worst {min((loss(q), q['sym'], q['d1']) for q in g)}")
    pess = sum(q["buy"] / (P.O[q["t0"], q["j"]] * 1.001) * max(0, q["px"] - P.L[q["t1"], q["j"]]) for q in hit if q["why"] == "stop") / 21; print(f"   if every normal stop had filled at the day's LOW instead: Rs {pess:.0f} less per schedule")
    print("4 CIRCUITS: exits by reason", dict(Counter(q["why"] for q in B)), "| sales on one-price down days:", sum(real[0][q["t1"], q["j"]] and q["why"] in ("stop", "gap_stop", "rule") for q in B), "| buys on one-price up days:", sum(real[1][q["t0"], q["j"]] for q in B), "| sales on days closing at a circuit band:", sum(strict[0][q["t1"], q["j"]] and q["why"] in ("stop", "gap_stop", "rule") for q in B))
    for n in LK:
        o = [(e[-1] - 50000, (np.maximum.accumulate(np.r_[50000, e])[1:] - e).max(), sum(q["stuck"] > 0 for q in r), min(loss(q) for q in r)) for m, k, r, e in X if m == n]; a = np.array(o); print(f"   {n:42s} average net {a[:, 0].mean():7.0f} worst start {a[:, 0].min():7.0f} drop {a[:, 1].mean():6.0f} | trades stuck per schedule {a[:, 2].mean():.1f} | worst trade {a[:, 3].min():.0%}")
    st = Counter((q["sym"], q["d1"], f"{loss(q):.0%}", q["stuck"]) for n, k, r, e in X if n.startswith("any") for q in r if q["stuck"]); print("   stuck examples (stock, date sold, loss, days stuck):", [k for k, v in st.most_common(8)])
    print("   vanished stocks closed at last price:", sorted({(q["sym"], q["d1"], f"{loss(q):.0%}") for q in B if q["why"] == "delisted"}))
    # 3: every stock held or ranked top 6 on any decision day: unexplained jumps in its lookback or holding period
    S = set()
    for t in T: S |= {(j, u) for j in W.rank(P, "M126", t)[:6] for u in range(t - 126, t + 1)}
    for q in B: S |= {(q["j"], u) for u in range(q["t0"], q["t1"] + 1)}
    z = dict(np.load(f)); big = []
    for j, u in S:
        if u < 1 or np.isnan(P.C[u, j]) or np.isnan(P.C[u - 1, j]): continue
        r = P.C[u, j] / P.C[u - 1, j] - 1; go = P.O[u, j] / P.C[u - 1, j] - 1
        if abs(go) > .12 or abs(r) > .25: big.append((P.D[u], str(P.S[j]), f"open {go:+.0%} close {r:+.0%} factor {z['fac'][u, j]:g} scheme={bool(P.other[u, j])}"))
    print(f"3 CORPORATE ACTIONS: {len(S)} stock-days behind the picks; adjusted split/bonus days among them: {sum(z['fac'][u, j] != 1 for j, u in S)}; jumps left (open over 12% or close over 25%): {len(big)}"); [print("   ", *b) for b in sorted(big)]
