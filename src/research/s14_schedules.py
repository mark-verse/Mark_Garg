"""Report-only: the monthly momentum result for all 21 possible start days (nothing is selected). Same rule, same costs."""
import numpy as np
from src.research import run_s14 as R, daily_panel as d
P = R.Panel(np.load(d.OUT))
for v in ("MOM126_F0", "MOM252_F0"):
    for w, (lo, hi) in R.WIN.items():
        i0 = next(i for i, x in enumerate(P.D) if x >= lo); L = [sum(q["net"] for q in R.run(P, v, P.D[i0 + k], hi)) for k in range(21)]; T = [i for i, x in enumerate(P.D) if lo <= x <= hi]
        print(f"{v} {w:8s} 21 start days: mean net {np.mean(L):8.0f} median {np.median(L):8.0f} worst {min(L):8.0f} best {max(L):8.0f} profitable {sum(x > 0 for x in L)}/21 | index on Rs 25,000: {25000 * (P.nifty[T[-1]] / P.nifty[T[0]] - 1):.0f}")
print("\nstock picking vs luck: mean over the 21 start days of the real net and of the random-stock net (same days, slots, holding length, stop)")
for v in ("MOM126_F0", "MOM252_F0"):
    for w, (lo, hi) in R.WIN.items():
        i0 = next(i for i, x in enumerate(P.D) if x >= lo); a, b = [], []; S = []
        for k in range(21): r = R.run(P, v, P.D[i0 + k], hi); a.append(sum(q["net"] for q in r)); b.append(R.control(P, r, 300)[1]); S.append(R.stats(r))
        print(f"{v} {w:8s} real {np.mean(a):8.0f} random {np.mean(b):8.0f} | real > random in {sum(x > y for x, y in zip(a, b))}/21 | mean PF {np.mean([s['pf'] for s in S]):.2f} mean DD {np.mean([s['dd'] for s in S]):.1f}% worst DD {max(s['dd'] for s in S):.1f}% trades {np.mean([s['n'] for s in S]):.0f}", flush=True)
