"""Point-in-time daily panel from the NSE bulletins: every EQ stock, survivors or not. python -m src.research.daily_panel -> data/raw/daily_panel.npz"""
import csv, datetime as dt, glob, os, re, sys
from collections import defaultdict
import numpy as np
from src.data import nse_events as E
OUT = os.environ.get("PANEL_OUT", "data/raw/daily_panel.npz"); LO = os.environ.get("PANEL_FROM", "2016-01-01"); HI = os.environ.get("PANEL_TO", "9999"); ETF = set(open("data/ref/nse_etf_symbols.txt").read().split())     # official ETF lists of 2017, 2020, 2023, 2026
# absent or incomplete in the bulletins; confirmed by the exchange's own price step (see TRIALS.md S14 data note)
OVERRIDE = {("2025-01-10", "SHRIRAMFIN"): (5.0,), ("2025-09-26", "NAZARA"): (2.0, 2.0),
            ("2015-03-19", "TECHM"): (2.0, 2.0), ("2015-06-15", "INFY"): (2.0,),
            # wording the reader could not parse; the price step on the day confirms each ratio (found by the 2026-12-22 audit)
            ("2010-11-24", "GREAVESCOT"): (5.0,), ("2011-06-09", "MANAPPURAM"): (2.0,), ("2012-06-07", "AVTNPL"): (10.0,), ("2014-01-27", "KSCL"): (5.0,), ("2014-03-27", "VIKASECO"): (10.0,),
            ("2014-06-09", "GRUH"): (2.0,), ("2014-09-12", "ATULAUTO"): (2.0,), ("2014-09-24", "LAOPALA"): (5.0,), ("2018-06-26", "CONCOR"): (2.0,)}
SCHEME = {("2015-06-03", "ADANIENT")}      # demerger ex-date; treated like every other scheme (sold at the close before)
COMPANY = {"IITL", "CAPTRUST", "CAPTRU-RE", "THEINVEST", "SILVERTUC", "FIRSTCRY", "MASTERTR", "VAML"}   # real companies whose names look like funds (checked one by one)
FUND = re.compile(r"\bETF\b|BEES|LIQUID|MUTUAL|\bMF\b|\bFUND\b|INVIT|\bREIT\b|GOLDSHARE|NIFTY|SENSEX|GOLD ETF|TRUST|SILVER|SILV\b|I?ETF$|AML\b", re.I)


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
    R = renames(); files = [f for f in sorted(glob.glob(f"{E.ROOT}/pd/*.txt")) if LO <= os.path.basename(f)[:10] <= HI]; D = [os.path.basename(f)[:10] for f in files]
    rows = [{} for _ in D]; nifty = np.full(len(D), np.nan); fund = set(); memo = {}
    for i, f in enumerate(files):
        for r in csv.reader(open(f, errors="replace")):
            if len(r) < 14: continue
            if r[3].strip().lower() in ("nifty 50", "s&p cnx nifty", "cnx nifty") and r[0].strip() == "Y": nifty[i] = float(r[8]); continue
            ser = r[1].strip()
            if ser not in ("EQ", "BE"): continue
            try: v = [float(r[k]) for k in (4, 5, 6, 7, 8, 9)]
            except ValueError: continue
            raw = r[2].strip(); s = canon(raw, D[i], R)
            if raw not in COMPANY and (raw in ETF or FUND.search(r[3]) or FUND.search(raw)): fund.add(s); continue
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
    cand = defaultdict(list); di = {d: i for i, d in enumerate(D)}; acts = defaultdict(list)
    for s, d, p in seen:
        if s in ix and d in di: acts[(ix[s], di[d])].append(p)
    for (j, i), ps in acts.items():
        for p in sorted(set(ps)):
            q = E.parse_purpose(p)
            if q["factor"] != 1: cand[(i, j)].append(q["factor"])
            div[i, j] = max(div[i, j], q["div"] or 0); other[i, j] |= q["other"]
    for (d, y), fs in OVERRIDE.items():
        if d in di and y in ix: cand[(di[d], ix[y])] = list(fs)
    for d, y in SCHEME:
        if d in di and y in ix: other[di[d], ix[y]] = True
    # bookkeeping check: an ex-date that was moved leaves a stale record, the same action can be worded twice, split + bonus can share a day. Keep the combination the exchange's own prices show.
    fixed = 0
    for (i, j), fs in cand.items():
        want = float(np.prod(fs)); pc, op = A[4][i - 1, j] if i else np.nan, A[1][i, j]; fac[i, j] = want
        if np.isnan(pc) or np.isnan(op) or abs(op * want / pc - 1) <= 0.12: continue
        best = min({1.0, want, *fs}, key=lambda x: abs(np.log(op * x / pc)))
        if best != want and abs(op * best / pc - 1) <= 0.12: fac[i, j] = best; fixed += 1; print("  factor from price:", D[i], syms[j], fs, "->", best)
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
