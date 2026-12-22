"""Are Angel One minute prices adjusted? Compares the exchange's raw OPEN (NSE bulletin) with Angel's 09:15 open: k = raw/angel must be constant between
corporate actions and step by exactly the bonus/split factor on the ex-date if Angel adjusts for it. Prints every step and whether an NSE record explains it."""
import glob, os, sys
import numpy as np
sys.path.insert(0, ".")
from src.data import nse_events as E

raw, act = E.raw_prices(), E.actions()
steps = explained = 0; days = same = 0; noraw = []
for f in sorted(glob.glob("data/raw/cache/*.npz")):
    s = os.path.basename(f)[:-4]; z = np.load(f); A = {d: o for d, o in zip(z["all_dates"], z["all_open"]) if o == o}
    D = [d for d in sorted(A) if d in raw.get(s, {}) and raw[s][d][1] > 0]
    if len(D) < 0.95 * len(A): noraw.append((s, len(D), len(A)))
    if not D: continue
    k = np.array([raw[s][d][1] / A[d] for d in D]); days += len(k)
    # robust level: median of 5 days on each side
    i = 5
    lv = np.array([np.median(k[max(0, j - 2):j + 3]) for j in range(len(k))])
    same += int((np.abs(k / lv - 1) < 0.003).sum())
    for j in range(1, len(k)):
        a, b = np.median(k[max(0, j - 5):j]), np.median(k[j:j + 5])
        if abs(a / b - 1) > 0.004 and abs(k[j] / b - 1) < 0.002 and abs(k[j - 1] / a - 1) < 0.002:
            steps += 1; near = act.get(s, {}).get(D[j]); ok = near is not None and abs((a / b) / near["factor"] - 1) < 0.01
            explained += ok; print(f"{s:11s} {D[j]} step x{a/b:.4f}  NSE: {near['raw'] if near else 'no record'}  {'OK' if ok else '<-- check'}")
    for d, q in act.get(s, {}).items():
        if q["factor"] != 1 and d in D and D.index(d) > 0:
            j = D.index(d); r = k[j - 1] / k[j]
            if abs(r / q["factor"] - 1) > 0.01: print(f"{s:11s} {d} NSE {q['raw']} factor {q['factor']:.3f} but step is {r:.3f}  <-- NOT adjusted as recorded")
print(f"stock-days compared {days}, open matches level within 0.3%: {same/days:.2%}; steps {steps}, explained by NSE bonus/split on the same date {explained}")
print("raw coverage gaps:", noraw)
