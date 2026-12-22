"""S21, information only (nothing can be chosen here): how much the verdict depends on the slippage guess and on stale closes."""
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from src.research import run_s21 as s


def clean(c, spot, d, w, side):
    """Like s.pick, but both legs must be busy (1,000+ contracts that day) and the spread price must fit its neighbours: at most 1.6x the average price per point of the spreads one step nearer and one step further."""
    W = max(50, 50 * round(w * spot / 50)); z = 1 if side == "PE" else -1; K = sorted((k for k in c if (k <= spot * (1 - d) if side == "PE" else k >= spot * (1 + d)) and k % 50 == 0), reverse=side == "PE")
    good = lambda k: k in c and c[k][1] >= 1000 and c[k][0] > 0
    for k in K[:3]:
        l = k - z * W; a, b = k + z * W, l - z * W
        if all(map(good, (k, l, a, b))):
            v, near, far = c[k][0] - c[l][0], c[a][0] - c[k][0], c[l][0] - c[b][0]
            if v > 0 and v <= 1.6 * max(.05, (near + far) / 2): return k, l, c[k][0], c[l][0]
    return None


def job(n):
    out = []
    for lab, ch_ in (("as registered", s.pick), ("clean prices ", clean)):
        for sl, fl in ((0, 0), (.01, .05), (.02, .05), (.05, .10)):
            T, sk = s.run(SP, CH, s.GRID[n], slip=sl, floor=fl, choose=ch_); x = np.array([t["net"] for t in T]); a = sum(t["net"] for t in T if t["exp"] < s.SEEN); b = sum(t["net"] for t in T if t["entry"] >= s.SEEN)
            out.append(f"{n:12s} {lab} slippage {sl:.0%}: n={len(x)} net {x.sum():8.0f} t {x.mean() / x.std(ddof=1) * len(x) ** .5:5.2f} | 2019-Nov 24 {a:8.0f} | since {b:8.0f} | worst {x.min():.0f} | without the best 5 {np.sort(x)[:-5].sum():.0f}")
        if n == "put_20_8" and ch_ is clean: out.append("   skipped with clean prices: " + str(dict(sk)))
    return out


SP, CH = s.load()
if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        for o in ex.map(job, list(s.GRID)): print("\n".join(o))
