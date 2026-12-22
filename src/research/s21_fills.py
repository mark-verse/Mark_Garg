"""S21 data check: were the prices used in the test realistic? For every leg traded: contracts that day, and the gap between its close and the straight line through the strikes 50 points either side (for smooth prices a small positive curve is normal, so only big gaps matter)."""
from collections import defaultdict
import numpy as np
from src.research import run_s21 as s

SP, CH = s.load()


def gap(c, k):
    a, b = c.get(k - 50), c.get(k + 50)
    return None if not a or not b or min(a[1], b[1]) == 0 else c[k][0] - (a[0] + b[0]) / 2


for n in ("put_20_4", "put_20_8", "condor_20_8"):
    T, _ = s.run(SP, CH, s.GRID[n]); Y = defaultdict(list); bad = []
    for t in T:
        for a, k, l in t["legs"]:
            c = CH[t["entry"]][(t["exp"], a)]; credit = c[k][0] - c[l][0]
            for x in (k, l): g = gap(c, x); Y[t["entry"][:4]].append((c[x][1], c[x][0], np.nan if g is None else abs(g) / c[x][0], t["net"]))
            G = [abs(g) for g in (gap(c, k), gap(c, l)) if g is not None]
            if min(c[k][1], c[l][1]) < 1000 or len(G) < 2 or max(G) > .25 * credit: bad.append((t["entry"], a, k, l, min(c[k][1], c[l][1]), round(credit, 1), [round(g, 1) for g in G], round(t["net"])))
    print(f"{n}: legs by year: typical (median) contracts, share under 1,000 contracts, median premium, median and 95th percentile gap from neighbours as % of premium")
    for y, v in sorted(Y.items()): v = np.array(v); print(f"  {y}: {np.median(v[:, 0]):9.0f}  {np.mean(v[:, 0] < 1000):4.0%}  Rs {np.median(v[:, 1]):5.1f}  {np.nanmedian(v[:, 2]):5.1%} {np.nanpercentile(v[:, 2], 95):5.1%}")
    D = {b[0] for b in bad}; keep = [t["net"] for t in T if t["entry"] not in D]; drop = [t["net"] for t in T if t["entry"] in D]
    print(f"  doubtful weeks (thin leg, or a gap over a quarter of the credit): {len(D)} of {len(T)}, net {sum(drop):.0f} | net of the sound weeks {sum(keep):.0f} (n={len(keep)}, win {np.mean(np.array(keep) > 0):.0%}, worst {min(keep):.0f})")
    F, _ = s.run(SP, CH, s.GRID[n], slip=.01, floor=.05); f = [t["net"] for t in F if t["entry"] not in D]; print(f"  sound weeks at 1% slippage: net {sum(f):.0f}, t {np.mean(f) / np.std(f, ddof=1) * len(f) ** .5:.2f}\n  examples:", bad[:3])
