"""Point-in-time daily panel from the NSE bulletins: every EQ stock, survivors or not. python -m src.research.daily_panel -> data/raw/cache/daily_panel.npz"""
import csv, datetime as dt, glob, os, re, sys
from collections import defaultdict
import numpy as np
from src.data import nse_events as E
OUT = "data/raw/cache/daily_panel.npz"
FUND = re.compile(r"\bETF\b|BEES|LIQUID|MUTUAL|\bMF\b|\bFUND\b|INVIT|\bREIT\b|GOLDSHARE|NIFTY|SENSEX|GOLD ETF|TRUST", re.I)


def renames():
    m = defaultdict(list)
    for r in csv.reader(open("data/ref/nse_symbolchange.csv", errors="replace")):
        if len(r) >= 4:
            try: m[r[1].strip()].append((dt.datetime.strptime(r[3].strip().title(), "%d-%b-%Y").date().isoformat(), r[2].strip()))
            except ValueError: pass
    return {k: sorted(v) for k, v in m.items()}


def canon(s, d, R):
    """Symbol used today for ticker s seen on day d (follows official changes that took effect after d)."""
    for _ in range(6):
        nxt = [(e, n) for e, n in R.get(s, []) if e > d]
        if not nxt: return s
        d, s = nxt[0]
    return s


def build():
    R = renames(); files = sorted(glob.glob(f"{E.ROOT}/pd/*.txt")); D = [os.path.basename(f)[:10] for f in files]
    rows = [{} for _ in D]; nifty = np.full(len(D), np.nan); fund = set(); memo = {}
    for i, f in enumerate(files):
        for r in csv.reader(open(f, errors="replace")):
            if len(r) < 14: continue
            if r[3].strip().lower() == "nifty 50" and r[0].strip() == "Y": nifty[i] = float(r[8]); continue
            ser = r[1].strip()
            if ser not in ("EQ", "BE"): continue
            try: v = [float(r[k]) for k in (4, 5, 6, 7, 8, 9)]
            except ValueError: continue
            raw = r[2].strip(); s = canon(raw, D[i], R)
            if FUND.search(r[3]) or FUND.search(raw): fund.add(s); continue
            if s in rows[i] and rows[i][s][-1]: continue        # keep the EQ row if both exist
            rows[i][s] = (*v, ser == "EQ")
    syms = sorted(set().union(*rows) - fund); ix = {s: j for j, s in enumerate(syms)}; A = np.full((6, len(D), len(syms)), np.nan, np.float64); eq = np.zeros((len(D), len(syms)), bool)
    for i, row in enumerate(rows):
        for s, v in row.items():
            if s in ix: A[:, i, ix[s]] = v[:6]; eq[i, ix[s]] = v[6]
    val = np.nan_to_num(A[5]); med = np.full_like(val, 0)
    for i in range(60, len(D)): med[i] = np.median(val[i - 59:i + 1], axis=0)
    keep = (np.sort(med, axis=1)[:, -160][:, None] <= med).any(0) & (med.max(0) > 0)
    # corporate actions on canonical symbols
    fac = np.ones((len(D), len(syms))); div = np.zeros_like(fac); other = np.zeros_like(eq); seen = {}
    for f in sorted(glob.glob(f"{E.ROOT}/bc/*.txt")):
        d0 = os.path.basename(f)[:10]
        for r in csv.reader(open(f, errors="replace")):
            if len(r) >= 10 and r[0].strip() in ("EQ", "BE") and E._iso(r[6]):
                s = canon(r[1].strip(), d0, R); seen[(s, E._iso(r[6]), re.sub(r"\s+", " ", r[9].strip()))] = 1
    di = {d: i for i, d in enumerate(D)}; acts = defaultdict(list)
    for s, d, p in seen:
        if s in ix and d in di: acts[(ix[s], di[d])].append(p)
    for (j, i), ps in acts.items():
        for p in sorted(set(ps)):
            q = E.parse_purpose(p)
            if q["factor"] != 1 and fac[i, j] != q["factor"]: fac[i, j] *= q["factor"]
            div[i, j] = max(div[i, j], q["div"] or 0); other[i, j] |= q["other"]
    k = np.where(keep)[0]
    np.savez_compressed(OUT, dates=np.array(D), syms=np.array(syms)[k], prev=A[0][:, k], o=A[1][:, k], h=A[2][:, k], l=A[3][:, k], c=A[4][:, k], val=A[5][:, k], med=med[:, k], eq=eq[:, k], fac=fac[:, k], div=div[:, k], other=other[:, k], nifty=nifty)
    print("days", len(D), "stocks", len(k), "funds excluded", len(fund))


def check():
    z = np.load(OUT); D, S = z["dates"], z["syms"]; o, c, f, dv, ot, med, prev = (z[k] for k in ("o", "c", "fac", "div", "other", "med", "prev"))
    top = np.argsort(-med, axis=1)[:, :100]; n = bad = pm = 0; out = []
    for i in range(61, len(D)):
        for j in top[i - 1]:
            if np.isnan(o[i, j]) or np.isnan(c[i - 1, j]): continue
            n += 1; pm += abs(prev[i, j] / c[i - 1, j] - 1) > 0.002
            g = o[i, j] / ((c[i - 1, j] - dv[i, j]) / f[i, j]) - 1
            if abs(g) > 0.15: bad += 1; out.append((D[i], S[j], f"{g:+.0%}", f"fac={f[i, j]:g} other={bool(ot[i, j])}"))
    print("stock-days in top 100:", n, "| exchange prev close differs from our last close:", pm, "| open jumps >15% after adjustment:", bad)
    for x in out: print("  ", *x)
    print("nifty missing days:", [str(D[i]) for i in np.where(np.isnan(z["nifty"]))[0]][:10], "| last-day top 10:", list(S[top[-1][:10]]))


if __name__ == "__main__":
    if "check" not in sys.argv: build()
    check()
