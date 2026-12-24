"""S23 (rules in backtests/TRIALS.md, fixed before the run): income tax on the bar, idle money, a momentum fund, a Nifty/gold core under the 8% limit, GTT stops.
  python -m src.data.etf_prices             first: fund prices from the NSE bulletins
  python -m src.research.run_s23 runs W     the locked M126_10, 21 start days, for each window W in WIN -> data/raw/s23_runs.W.pkl
  python -m src.research.run_s23 A|B|C|D|E  one part each"""
import copy, csv, glob, pickle, sys
from collections import defaultdict
from functools import lru_cache
from multiprocessing import Pool
import numpy as np
from src.research import paper_m126 as F, run_s14 as R, run_s16 as W, watch

RUNS, END, SLIP, ST, LT, FREE, SLAB = "data/raw/s23_runs", "2026-12-18", .001, .208, .13, 125_000.0, .312
WIN = {"2011-2021": ("data/raw/daily_panel_decade.npz", "2011-01-01", "2021-12-31", False), "2022-2026": ("data/raw/daily_panel.npz", "2022-01-01", END, True), "2022-09..2026": ("data/raw/daily_panel.npz", "2022-09-01", END, True)}
SPLIT = {("NIFTYBEES", "2019-12-19"): 10, ("GOLDBEES", "2019-12-19"): 100, ("MOMOMENTUM", "2022-08-11"): 5, ("ICICIMOM30", "2022-08-12"): 10, ("HDFCMOMENT", "2023-10-20"): 10}      # face-value splits, each checked against the price step
DIV = {("NIFTYBEES", "2012-03-09"): 10, ("NIFTYBEES", "2013-03-13"): 7.5, ("NIFTYBEES", "2014-03-10"): 7, ("NIFTYBEES", "2015-02-18"): 8}      # Rs per unit, from the bulletins; none in 2010-2011
NEXT = {"ICICIMOM30": "MOM30IETF"}      # renamed 2023-12-20
MIX = {"NIFTY only": (1, 0), "GUIDE 75/15/10": (.75, .15), "HALF 50/50": (.5, .5)}


def fy(d): return int(d[:4]) - (d[5:7] < "04")
def longterm(a, b): return b > f"{int(a[:4]) + 1}{a[4:]}"
def span(a, b): return (np.datetime64(b) - np.datetime64(a)).astype(int) / 365.25


def tax(T, kind="eq", slab=SLAB):
    """T = (bought, sold, taxable gain); today's rates, per April-March year. A short-term loss is used only against short-term gains, up to 8 years later, never wasted on gains that are free anyway: the kindest reading for the strategy."""
    s, l = defaultdict(float), defaultdict(float)
    for a, b, g in T: (l if longterm(a, b) and kind != "cash" else s)[fy(b)] += g
    out, carry = 0.0, {}
    for y in sorted(set(s) | set(l)):
        g = s[y]
        for k in sorted(carry):
            if g > 0 and y - k <= 8: u = min(g, carry[k]); g -= u; carry[k] -= u
        if g < 0: carry[y] = -g
        out += (ST if kind == "eq" else slab) * max(g, 0) + LT * max(0, l[y] - (FREE if kind == "eq" else 0))
    return out


def charge(buy, sell, kind):
    """Angel One delivery charges for one order in a fund: eq = equity fund, gold, cash = liquid fund."""
    x = buy + sell
    if x <= 0: return 0.0
    return 1.18 * (max(5.0, min(20.0, .001 * x)) + .000030699 * x + x * 10 / 1e7) + .00015 * buy + (23.6 + (.00001 * sell if kind == "eq" else 0) if sell else 0)


def taxable(r, cf0):
    """Gain of one share trade of run_s16.run as the tax office counts it: STT is not deductible, dividends are not part of it."""
    x = r["q"] * r["px"] * (1 - SLIP) / cf0; return x - r["buy"] - (r["costs"] - .001 * (r["buy"] + x))


@lru_cache(None)
def rows():
    o = defaultdict(list)
    for r in csv.DictReader(open("data/raw/etf_daily.csv")): o[r["symbol"]].append((r["date"], float(r["open"]), float(r["close"]), float(r["value"])))
    return o


def series(s):
    """Dates, opens and closes with splits undone and dividends put back in."""
    a = [(s, *r) for r in rows()[s]] + [(NEXT[s], *r) for r in (rows()[NEXT[s]] if s in NEXT else [])]; f, D, O, C = 1.0, [], [], []
    for n, (q, d, o, c, _) in enumerate(a):
        f *= SPLIT.get((q, d), 1); v = DIV.get((q, d), 0)
        if v: p = a[n - 1][3]; f *= p / (p - v)
        D.append(d); O.append(o * f); C.append(c * f)
    return D, np.array(O), np.array(C)


def hold(s, a, b, money=15_000.0, kind="eq"):
    """Buy at the open of the first session from a, sell at the close of the last session to b: net after charges, tax, worst fall in Rs on daily closes."""
    D, O, C = series(s); i = next(k for k, d in enumerate(D) if d >= a); j = max(k for k, d in enumerate(D) if d <= b); v = money / (O[i] * (1 + SLIP)) * C[i:j + 1]; x = v[-1] * (1 - SLIP); g = x - money - charge(money, 0, kind) - charge(0, x, kind)
    t = tax([(D[i], D[j], g)], kind); return dict(net=g, tax=t, after=g - t, drop=(np.maximum.accumulate(np.r_[money, v])[1:] - v).max(), a=D[i], b=D[j])


def job(k):
    r, eq = W.run(P, "M126", .10, T, k, lock=LK); G = []
    for q in r:
        c, j = P.cf[q["t0"], q["j"]], q["j"]; row = dict(sym=q["sym"], a=P.D[q["t0"]], b=P.D[q["t1"]], net=q["net"], gain=taxable(q, c), why=q["why"])
        if q["why"] in ("stop", "gap_stop"):
            lv = q["buy"] / q["q"] * .9 * c; t = next(t for t in range(q["t0"], q["t1"] + 1) if P.L[t, j] <= lv * (1 + 1e-9)); n = next((u for u in range(t + 1, len(P.D)) if not np.isnan(P.O[u, j])), None)
            row.update(day=P.D[t], level=lv, o=P.O[t, j], h=P.H[t, j], nxt=P.O[n, j] if n else np.nan, qty=q["q"] / c)
        G.append(row)
    return dict(k=k, trades=G, net=eq[-1] - R.CAP, drop=(np.maximum.accumulate(np.r_[R.CAP, eq])[1:] - eq).max())


def runs(name):
    global P, T, LK
    F.setup(); f, a, b, wl = WIN[name]; P = R.Panel(np.load(f)); LK = F.locks(P)
    if wl: P = copy.copy(P); P.U = P.U & ~watch.blocked(P)
    T = [t for t, d in enumerate(P.D) if a <= d <= b]
    with Pool(3) as p: X = p.map(job, range(21))
    pickle.dump(dict(D=[P.D[t] for t in T], runs=X), open(f"{RUNS}.{name}.pkl", "wb")); print(name, P.D[T[0]], P.D[T[-1]], "| average net", round(np.mean([x["net"] for x in X])), "worst", round(min(x["net"] for x in X)), "best", round(max(x["net"] for x in X)), "| average drop", round(np.mean([x["drop"] for x in X])))


def load(name): return pickle.load(open(f"{RUNS}.{name}.pkl", "rb"))
def after(x): return x["net"] - tax([(t["a"], t["b"], t["gain"]) for t in x["trades"]])
def verdict(g): print("  PASS RULE", {k: bool(v) for k, v in g.items()}, "->", "PASS" if all(g.values()) else "FAIL")


def part_a():
    for w in ("2011-2021", "2022-2026"):
        X = load(w); f = hold("NIFTYBEES", X["D"][0], X["D"][-1]); b = [x["net"] for x in X["runs"]]; a = [after(x) for x in X["runs"]]; n = [t for x in X["runs"] for t in x["trades"]]; lt = [t for t in n if longterm(t["a"], t["b"])]
        print(f"A {w} strategy, 21 runs: before tax {np.mean(b):.0f}, tax {np.mean(b) - np.mean(a):.0f}, after tax {np.mean(a):.0f} (worst {min(a):.0f}, best {max(a):.0f}), average worst fall Rs {np.mean([x['drop'] for x in X['runs']]):.0f}")
        print(f"  Nifty fund on Rs 15,000, dividends in: after costs {f['net']:.0f}, tax {f['tax']:.0f}, worst fall Rs {f['drop']:.0f} | runs above it: before tax {sum(x > f['net'] for x in b)}/21, after tax {sum(x > f['after'] for x in a)}/21")
        print(f"  added after the first run: runs whose worst fall stayed within Rs 4,000 (the 8% limit) {sum(x['drop'] <= 4000 for x in X['runs'])}/21; after tax a year {np.mean(a) / span(X['D'][0], X['D'][-1]):.0f}")
        print(f"  trades held over 12 months: {len(lt)} of {len(n)}, with {sum(t['gain'] for t in lt if t['gain'] > 0) / sum(t['gain'] for t in n if t['gain'] > 0):.0%} of all winnings")


def parking():
    """The growth-type liquid fund with the largest median traded value over the last 60 sessions, listed at least one year."""
    c = {s: float(np.median([r[3] for r in v[-60:]])) for s, v in rows().items() if ("LIQ" in s or s == "CASHIETF") and len(v) >= 252 and v[-1][0] >= END and v[-1][2] / v[0][2] - 1 > .01 and min(b[2] / a[2] for a, b in zip(v, v[1:])) > .97}
    return max(c, key=c.get), c


def part_b():
    s, c = parking(); D, O, C = series(s); n = sum(d <= END for d in D); D, O, C = D[:n], O[:n], C[:n]; print("B growth-type liquid funds, Rs crore traded a day:", {k: round(v / 1e7, 1) for k, v in sorted(c.items(), key=lambda a: -a[1])}, "->", s)
    def net(i, j, X=O): x = 35_000 * C[j] / (X[i] * (1 + SLIP)) * (1 - SLIP); return x - 35_000 - charge(35_000, 0, "cash") - charge(0, x, "cash")
    w = [net(i, i + 251) for i in range(n - 251)]; fall = 1 - C / np.maximum.accumulate(C); full = net(0, n - 1); y = span(D[0], D[-1])
    print(f"  {s} {D[0]}..{D[-1]} ({y:.2f} years): {(C[-1] / C[0]) ** (1 / y) - 1:.2%} a year before charges, last 252 sessions {C[-1] / C[-253] - 1:.2%} | Rs 35,000 over the whole time: {full:.0f} after costs; after tax at 0 / 5.2 / 20.8 / 31.2%: {[round(full * (1 - t)) for t in (0, .052, .208, .312)]}")
    print(f"  {len(w)} stretches of 252 sessions, after costs: worst {min(w):.0f}, best {max(w):.0f}, latest {w[-1]:.0f} (after 31.2% tax {w[-1] * .688:.0f}) | deepest fall below the highest close {fall.max():.3%}, days with a lower close {np.mean(C[1:] < C[:-1]):.0%}")
    g = O[1:] / C[:-1] - 1; z = [net(i, i + 251, C) for i in range(n - 251)]; up = [d[:4] for d, x in zip(D[1:], g) if x > .005]
    print(f"  added after the first run, not part of the rule: opened more than 0.5% above the last close on {len(up)} of {n - 1} days {({y: up.count(y) for y in ('2024', '2025', '2026')})}, highest {g.max():+.1%}; bought at a closing price instead of the open: worst {min(z):.0f}, best {max(z):.0f}, latest {z[-1]:.0f}")
    verdict({"every 252 sessions above 0": min(w) > 0, "never more than 0.5% below its highest close": fall.max() <= .005, "above 0 after 31.2% tax": full * (1 - SLAB) > 0}); q, ix = dict(zip(D, C)), {}
    for f in sorted(glob.glob("data/raw/ind/*.csv")):
        for r in csv.reader(open(f, errors="replace")):
            if r and r[0] == "Nifty 1D Rate Index": x = r[1].split("-"); ix[f"{x[2]}-{x[1]}-{x[0]}"] = float(r[5])
    k = sorted(set(q) & set(ix)); print(f"  data check {k[0]}..{k[-1]}: fund {q[k[-1]] / q[k[0]] - 1:.2%}, Nifty 1D Rate Index {ix[k[-1]] / ix[k[0]] - 1:.2%}")


def by_year(s, a):
    """Close-to-close return per calendar year; the first year starts at the first close from a."""
    D, _, C = series(s); q = [(d, c) for d, c in zip(D, C) if a <= d <= END]; o, last = {}, q[0][1]
    for y in sorted({d[:4] for d, _ in q}): e = [c for d, c in q if d[:4] == y][-1]; o[y] = f"{e / last - 1:+.1%}"; last = e
    return o


def part_c():
    a0 = "2022-09-01"; X = load("2022-09..2026")["runs"]; m, n = hold("ICICIMOM30", a0, END), hold("NIFTYBEES", a0, END); a = [after(x) for x in X]; d = np.mean([x["drop"] for x in X])
    for k, v in (("momentum fund", m), ("Nifty fund", n)): print(f"C {k:13s} {v['a']}..{v['b']} on Rs 15,000: after costs {v['net']:.0f}, tax {v['tax']:.0f}, worst fall Rs {v['drop']:.0f}")
    print(f"C M126_10, 21 runs: before tax {np.mean([x['net'] for x in X]):.0f}, after tax {np.mean(a):.0f} (worst {min(a):.0f}, best {max(a):.0f}), average worst fall Rs {d:.0f} | runs above the momentum fund {sum(x > m['after'] for x in a)}/21, above the Nifty fund {sum(x > n['after'] for x in a)}/21")
    verdict({"above the Nifty fund": m["after"] > n["after"], "above M126_10": m["after"] > np.mean(a), "smaller worst fall than M126_10": m["drop"] < d})
    print("  by year, momentum fund", by_year("ICICIMOM30", a0), "| Nifty fund", by_year("NIFTYBEES", a0)); Q = {s: dict(zip(*[series(s)[i] for i in (0, 2)])) for s in ("ICICIMOM30", "HDFCMOMENT", "MOMOMENTUM", "MOMENTUM", "NIFTYBEES")}
    k = sorted(x for x in set.intersection(*map(set, Q.values())) if "2022-11-01" <= x <= END); print(f"  data check, closes {k[0]}..{k[-1]}, % a year:", {s: round(100 * float((v[k[-1]] / v[k[0]]) ** (1 / span(k[0], k[-1])) - 1), 1) for s, v in Q.items()})


def core(D, N, G, L, l0, w, s):
    """Rs 50,000: share s in the mix w = (Nifty, gold), the rest cash, which sits in the liquid fund L from day l0 on (under Rs 500 stays idle). Orders at the close: first day, first session of each April, l0 (idle cash only); everything is sold at the last close. Units may be fractions."""
    X, K = (N, G, L), ("eq", "gold", "cash"); lots, T, cash, eq, weights = ([], [], []), ([], [], []), 50_000.0, [], {}
    def worth(a, i): return sum(q for q, _, _ in lots[a]) * X[a][i] if lots[a] else 0.0
    def buy(a, i, m):
        nonlocal cash
        m = min(m, cash)
        if m > 1: q = (m - charge(m, 0, K[a])) / (X[a][i] * (1 + SLIP)); cash -= m; lots[a].append([q, D[i], m / q])
    def sell(a, i, m):
        nonlocal cash
        if not lots[a]: return
        q = min(m / X[a][i], sum(u for u, _, _ in lots[a]))
        if q * X[a][i] <= 1: return
        x = q * X[a][i] * (1 - SLIP); x -= charge(0, x, K[a]); cash += x; p = x / q
        while q > 1e-9 and lots[a]:
            b = lots[a][0]; z = min(q, b[0]); T[a].append((b[1], D[i], z * (p - b[2]))); b[0] -= z; q -= z
            if b[0] < 1e-9: lots[a].pop(0)
    for i, d in enumerate(D):
        april = i > 0 and d[5:7] == "04" and D[i - 1][:7] != d[:7]; end = i == len(D) - 1
        if end: [sell(a, i, 1e12) for a in range(3)]
        elif i == 0 or april:
            v = cash + sum(worth(a, i) for a in range(3)); gap = [v * s * w[a] - worth(a, i) for a in (0, 1)]; [sell(a, i, -gap[a]) for a in (0, 1) if gap[a] < 0]; need = sum(g for g in gap if g > 0)
            if lots[2] and need > cash: sell(2, i, (need - cash) * 1.001 + 50)
            for a in (0, 1): buy(a, i, max(gap[a], 0))
        if i >= l0 and not end and (i in (0, l0) or april) and cash > 500: buy(2, i, cash)
        v = cash + sum(worth(a, i) for a in range(3)); eq.append(v)
        if i == 0 or april: weights[d] = [worth(a, i) / v for a in range(3)]
    eq = np.array(eq); pk = np.maximum.accumulate(np.r_[50_000.0, eq])[1:]; f = (pk - eq) / pk; net = eq[-1] - 50_000; t = sum(tax(T[a], K[a]) for a in range(3))
    return dict(net=net, tax=t, after=net - t, drop=100 * f.max(), low=D[int(f.argmax())], rs=(pk - eq).max(), weights=weights, eq=eq)


def part_d():
    Q = {a: dict(zip(*[series(s)[i] for i in (0, 2)])) for a, s in (("N", "NIFTYBEES"), ("G", "GOLDBEES"), ("L", parking()[0]))}; days = sorted(set(Q["N"]) & set(Q["G"])); R1, R2 = {}, {}
    def window(lo, hi):
        D = [d for d in days if lo <= d <= hi]; l0 = next((i for i, d in enumerate(D) if d in Q["L"]), len(D)); return D, *(np.array([Q[a][d] for d in D]) for a in "NG"), np.array([Q["L"].get(d, np.nan) for d in D]), l0
    A, B = window("2011-01-01", "2021-12-31"), window("2022-01-01", END); L = B[3]
    for i in range(1, len(L)): L[i] = L[i - 1] if np.isnan(L[i]) else L[i]      # a day without a trade in the liquid fund keeps its last price
    m = {w: np.mean([after(x) for x in load(w)["runs"]]) for w in ("2011-2021", "2022-2026")}; c = core(*B, (0, 0), 0.0); print(f"D cash fund from {B[0][B[4]]}, idle before | to beat in 2022-2026 after costs and tax: M126_10 with the rest idle {m['2022-2026']:.0f}, everything in cash {c['after']:.0f}")
    for k, w in MIX.items():
        t = {s: core(*A, w, s / 10) for s in range(1, 11)}; print(f"  {k:14s} 2011-2021 worst fall % by share 10..100%: {[round(float(x['drop']), 1) for x in t.values()]}"); s = max((s for s, x in t.items() if x["drop"] <= 8), default=0)
        if not s: print("   no share stays within 8%"); continue
        a, b = R1[k], R2[k] = t[s], core(*B, w, s / 10)
        for n, x in (("2011-2021", a), ("2022-2026", b)): print(f"    share {s * 10}% {n}: after costs {x['net']:.0f}, tax {x['tax']:.0f}, after tax {x['after']:.0f}; worst fall {x['drop']:.1f}% (Rs {x['rs']:.0f}, low {x['low']}); M126_10 after tax {m[n]:.0f}")
        g = {"fall at most 8% in 2022-2026": b["drop"] <= 8, "above M126_10 with the rest idle": b["after"] > m["2022-2026"], "above everything in cash": b["after"] > c["after"]}
        if w[1]: g["more profit per rupee of fall than NIFTY only, 2011-2021"] = a["after"] / a["rs"] > R1["NIFTY only"]["after"] / R1["NIFTY only"]["rs"]; g["same, 2022-2026"] = b["after"] / b["rs"] > R2["NIFTY only"]["after"] / R2["NIFTY only"]["rs"]
        print("    profit per rupee of worst fall:", round(a["after"] / a["rs"], 2), round(b["after"] / b["rs"], 2)); verdict(g)


def gtt(level, o, h):
    """Angel One GTT: a limit sell 1% below the trigger. Below the limit at the open it waits; not filled that day = cancelled."""
    lim = .99 * level; return "filled" if o >= lim else "late" if h >= lim else "failed"


def part_e():
    for w in ("2011-2021", "2022-2026"):
        n, S = 0, {}
        for t in (t for x in load(w)["runs"] for t in x["trades"] if "level" in t): n += 1; S[t["sym"], t["a"], t["day"]] = t
        g = {k: [t for t in S.values() if gtt(t["level"], t["o"], t["h"]) == k] for k in ("filled", "late", "failed")}; e = [(t["o"] - t["nxt"]) * t["qty"] for t in g["failed"] if t["nxt"] == t["nxt"]]
        print(f"E {w}: {n} stops in 21 runs, {len(S)} different ones: filled at once {len(g['filled'])}, filled later that day {len(g['late'])}, FAILED {len(g['failed'])} ({len(g['failed']) / len(S):.1%})" + (f" | after a failure, selling at the next open instead of that open changes the result by Rs {-np.mean(e):+.0f} on average, worst {-max(e):+.0f}" if e else ""))


if __name__ == "__main__":
    if sys.argv[1] == "runs": runs(sys.argv[2])
    else: dict(A=part_a, B=part_b, C=part_c, D=part_d, E=part_e)[sys.argv[1]]()
