"""S22: buy stocks joining Nifty 50, Next 50 or Sensex after the announcement, sell at the close when index funds must trade; leavers with the sign flipped. Rules and pass rule in backtests/TRIALS.md (S22).
  python -m src.research.run_s22 events    # the event list and the proof that it is complete; no returns
  python -m src.research.run_s22 run"""
import bisect, csv, datetime as dt, glob, json, os, sys
from collections import Counter, defaultdict
import numpy as np
from src.data import index_events as ie
from src.research import daily_panel as d
from src.research.run_s14 import SLIP, cost

SLOT, LO, HI, DEFER, DEFERRED = 50_000 / 3, "2015-01-01", "2026-12-18", "2020-03-23", "2020-02-18"
BANDS = ("2", "5", "10"); CLASH, NOT_SWAPS = [], json.load(open("data/ref/index_events_notes.json"))


def events():
    """One dict per stock and announcement, as first published. A Nifty 50 / Next 50 move counts once, on its Nifty 50 side."""
    _, E = ie.load(); G, out = defaultdict(dict), []
    for p, i, side, sym, eff, cl in E:
        if p[:10] + "|" + sym in NOT_SWAPS.get("skip", {}) or eff is None: continue
        o = G[(p[:10], eff, cl)].setdefault(sym, {}).setdefault(i, side)
        if o != side: CLASH.append((p, sym, i, o, side))
    for x in NOT_SWAPS.get("add", []): G[(x["pub"], x["eff"], x["cl"])].setdefault(x["sym"], {})[x["idx"]] = x["side"]
    for (p, eff, cl), S in G.items():
        for sym, x in S.items(): i = "N50" if "N50" in x else "NN50"; out.append(dict(pub=p, eff=eff, cl=cl, idx=i, side=x[i], sym=sym, both=len(x) == 2))
    for r in csv.DictReader(open("data/ref/sensex_changes.csv")): out += [dict(pub=r["published"], eff=r["effective"], cl=None, idx="SENSEX", side=s, sym=q) for s, k in (("IN", "in"), ("OUT", "out")) for q in r[k].split()]
    out.sort(key=lambda e: (e["pub"], e["idx"], e["side"], e["sym"])); keep = []
    for e in out:      # the same change published again (brought forward, repeated): the first publication is the trade, the last date before the exit is the exit
        o = next((k for k in keep if (k["idx"], k["side"], k["sym"]) == (e["idx"], e["side"], e["sym"]) and e["pub"] <= k["eff"] and k["pub"] < e["pub"] and not (k["pub"] == DEFERRED and e["pub"] > DEFER)), None)
        if o: o.setdefault("moved", []).append((e["pub"], e["eff"])); o["eff"], o["cl"] = e["eff"], e["cl"]
        else: keep.append(e)
    for e in keep:
        if e["pub"] == DEFERRED and "moved" not in e: e["void"] = True
    return keep


def replay(E):
    """Proof of completeness: walk back from today's official Nifty 100 list (Nifty 50 + Next 50). A joiner must be in the list before it is taken out, a leaver must not be there, and the size must stay near 100. Sensex: joins and leaves of a stock must alternate."""
    R = d.renames(); now = {r["symbol"] for r in csv.DictReader(open("data/ref/nifty100_universe.csv"))}; S = set(now); bad, size = [], []; g = defaultdict(lambda: ([], []))
    for e in E:
        if e["idx"] != "SENSEX" and not e.get("void"): g[(e["eff"], e["pub"])][e["side"] == "OUT"].append((d.canon(e["sym"], e["pub"], R), e))
    for k in sorted(g, reverse=True):
        I, O = g[k]; two = {c for c, e in I + O if e["idx"] == "N50" and e.get("both")}      # moved between the two indices: stays in the 100
        for c, e in I:
            if c in two: continue
            if c not in S: bad.append((*k, c, "joined, but is not in the later list"))
            S.discard(c)
        for c, e in O:
            if c in two: continue
            if c in S: bad.append((*k, c, "left, but is in the later list"))
            S.add(c)
        size.append((k[0], len(S)))
    q = defaultdict(list); [q[d.canon(e["sym"], e["pub"], R)].append((e["eff"], e["side"])) for e in E if e["idx"] == "SENSEX"]
    for c, v in q.items(): v.sort(); bad += [("SENSEX", c, a, b) for a, b in zip(v, v[1:]) if a[1] == b[1]]
    return bad + [("list size going back", len(now), size)]


def barred(sym, day, R, files, memo={}):
    """On the ASM/GSM list or in a 2/5/10% band, by the last list dated before the entry day (None = no list that old)."""
    i = bisect.bisect_left(files, day) - 1
    if i < 0: return None
    f = files[i]
    if f not in memo: memo[f] = {d.canon(r[0], f, R) for r in csv.reader(open(f"data/raw/watch/{f}.csv")) if r[1] in BANDS or any(x not in ("", "100", "-", "NA") for x in r[2:5])}
    return sym in memo[f]


def trades(E, mult=1.0):
    z = np.load("data/raw/daily_panel_full.npz"); D = [str(x) for x in z["dates"]]; ix = {str(s): j for j, s in enumerate(z["syms"])}; R = d.renames(); files = sorted(os.path.basename(f)[:10] for f in glob.glob("data/raw/watch/*.csv"))
    J = sorted({ix[c] for e in E if (c := d.canon(e["sym"], e["pub"], R)) in ix}); at = {j: n for n, j in enumerate(J)}; A = {k: z[k][:, J] for k in ("o", "c", "fac", "div", "other")}; cf = np.cumprod(A["fac"], axis=0); N = z["nifty"]; T, left = [], []
    for e in E:
        c = d.canon(e["sym"], e["pub"], R); why = None
        if c not in ix: left.append((e, "not in the price data")); continue
        j = at[ix[c]]; a = bisect.bisect_right(D, e["pub"]); b = bisect.bisect_left(D, e["eff"]) - 1; end = "c"
        if e.get("void"): b, end = bisect.bisect_right(D, DEFER), "o"
        if e["cl"] and not e.get("void") and D[min(b, len(D) - 1)] != e["cl"]: e["clash"] = (e["cl"], D[b])
        if e["eff"] > HI and b >= len(D) - 1 and e["eff"] > (dt.date.fromisoformat(D[-1]) + dt.timedelta(4)).isoformat(): left.append((e, "not finished yet")); continue
        if a >= len(D) or b < a: left.append((e, "no session between announcement and change")); continue
        o, x = A["o"][a, j], A[end][b, j]; bar = barred(c, D[a], R, files) if e["side"] == "IN" else False
        if np.isnan(o) or np.isnan(x) or o <= 0: why = "no price at entry or exit"
        elif A["other"][a + 1:b + 1, j].any(): why = "demerger or similar inside the window"
        elif bar: why = "on the ASM/GSM/tight-band list"
        if why: left.append((e, why)); continue
        div = float(np.nansum((A["div"] * cf / A["fac"])[a + 1:b + 1, j])); en, ex = o * cf[a, j], x * cf[b, j]; nif = N[b] / N[a - 1] - 1
        if end == "o": nif = N[b - 1] / N[a - 1] - 1
        r = (ex + div) / en - 1; t = dict(e, sym=c, a=D[a], b=D[b], days=b - a + 1, gross=r, nifty=nif, nolist=bar is None)
        if e["side"] == "IN": buy = SLOT * (1 + SLIP); sell = SLOT * ex / en * (1 - SLIP); t["net"] = sell - buy + SLOT * div / en - cost(buy, sell) * mult - (mult - 1) * SLIP * SLOT * 2; t["ex"] = t["net"] - SLOT * nif
        else: fee = (.0005 + 4e-5 + 2e-5 + 40 * 1.18 / 700_000 + 2 * SLIP) * mult; t["net"] = SLOT * (-r - fee); t["ex"] = t["net"] + SLOT * nif
        T.append(t)
    return T, left


def tstat(T, k="ex"):
    g = defaultdict(list); [g[t["pub"]].append(t[k]) for t in T]; m = np.array([np.mean(v) for v in g.values()]); return m.mean() / m.std(ddof=1) * len(m) ** .5 if len(m) > 2 else float("nan")


def line(T):
    if not T: return "none"
    n, x, g = (np.array([t[k] for t in T]) for k in ("net", "ex", "gross")); sg = 1 if T[0]["side"] == "IN" else -1
    return f"n={len(T):3d} held {np.mean([t['days'] for t in T]):4.1f} sessions | stock move {g.mean():+6.2%} Nifty {np.mean([t['nifty'] for t in T]):+6.2%} | net a trade {n.mean():+6.0f} ({n.mean() / SLOT:+.2%}) win {np.mean(n > 0):3.0%} total {n.sum():+8.0f} | beyond Nifty {x.mean():+6.0f} ({x.mean() / SLOT:+.2%}) t {tstat(T):+.2f} | best {n.max():+.0f} worst {n.min():+.0f}"


def gates(T, T2, need=2.0):
    m = lambda X, k: np.mean([t[k] for t in X]) if X else -1; late = [t for t in T if t["b"] >= "2022"]; yr = defaultdict(list); [yr[t["b"][:4]].append(t["ex"]) for t in late]; best = sorted(T, key=lambda t: -t["net"])[3:]; bx = sorted(T, key=lambda t: -t["ex"])[3:]
    return {"a all years": m(T, "net") > 0 and m(T, "ex") > 0, "b 2022-26": m(late, "net") > 0 and m(late, "ex") > 0 and sum(np.mean(v) > 0 for v in yr.values()) >= 3, "c costs doubled": m(T2, "net") > 0 and m(T2, "ex") > 0, "d without best 3": m(best, "net") > 0 and m(bx, "ex") > 0, f"e t>={need}": tstat(T) >= need}


def main():
    E = events(); T, left = trades(E); T2, _ = trades(E, 2.0); L, S, L2 = [t for t in T if t["side"] == "IN"], [t for t in T if t["side"] == "OUT"], [t for t in T2 if t["side"] == "IN"]
    print("LONG: stocks joining\n  all indices ", line(L)); [print(f"  {i:11s} ", line([t for t in L if t["idx"] == i])) for i in ("N50", "NN50", "SENSEX")]
    print("  by year of exit (all indices)"); [print("   ", y, line([t for t in L if t["b"][:4] == y])) for y in sorted({t["b"][:4] for t in L})]
    for i in ("N50", "NN50", "SENSEX"): print(f"  {i} by year, net % beyond Nifty (trades):", "  ".join(f"{y} {np.mean([t['ex'] for t in X]) / SLOT:+.1%} ({len(X)})" for y in sorted({t["b"][:4] for t in L}) if (X := [t for t in L if t["idx"] == i and t["b"][:4] == y])))
    for lab, a, b in (("2015-2018", "2015", "2019"), ("2019-2021", "2019", "2022"), ("2022-2026", "2022", "2027")): print("  " + lab, line([t for t in L if a <= t["b"] < b]))
    print("\nSHORT: stocks leaving (information only, needs futures)\n  all indices ", line(S)); [print(f"  {i:11s} ", line([t for t in S if t["idx"] == i])) for i in ("N50", "NN50", "SENSEX")]
    for lab, a, b in (("2015-2018", "2015", "2019"), ("2019-2021", "2019", "2022"), ("2022-2026", "2022", "2027")): print("  " + lab, line([t for t in S if a <= t["b"] < b]))
    print("\nPASS RULE, long side")
    for i, need in ((None, 2.0), ("N50", 2.4), ("NN50", 2.4), ("SENSEX", 2.4)): g = gates([t for t in L if i in (None, t["idx"])], [t for t in L2 if i in (None, t["idx"])], need); print(f"  {i or 'POOLED':7s}", "PASS" if all(g.values()) else "FAIL", {k: "ok" if v else "NO" for k, v in g.items()})
    print("\nleft out:"); [print("  ", e["pub"], e["idx"], e["side"], e["sym"], "|", w) for e, w in left]; print("joined before any ASM/GSM list exists:", sum(t["nolist"] for t in L), "of", len(L)); print("date clashes:", [(e["sym"], e["pub"], e["clash"]) for e in E if "clash" in e])
    top = sorted(L, key=lambda t: t["net"]); print("worst longs:", [(t["sym"], t["idx"], t["a"], t["b"], f"{t['gross']:+.1%}", round(t["net"])) for t in top[:5]]); print("best longs:", [(t["sym"], t["idx"], t["a"], t["b"], f"{t['gross']:+.1%}", round(t["net"])) for t in top[-5:]])
    os.makedirs("backtests/results", exist_ok=True)
    with open("backtests/results/s22_trades.csv", "w", newline="") as f: w = csv.writer(f); w.writerow(["published", "index", "side", "symbol", "entry_open", "exit_close", "stock_move", "nifty", "net_rs", "net_beyond_nifty_rs"]); w.writerows([t["pub"], t["idx"], t["side"], t["sym"], t["a"], t["b"], round(t["gross"], 5), round(t["nifty"], 5), round(t["net"], 1), round(t["ex"], 1)] for t in T)


def show():
    E = events(); print(len(E), "events", Counter((e["idx"], e["side"]) for e in E)); g = defaultdict(lambda: defaultdict(list)); [g[(e["pub"], e["eff"], e["cl"])][f"{e['idx']} {e['side']}"].append(e["sym"]) for e in E]
    for k in sorted(g, key=lambda k: k[0]): print(*k, {a: " ".join(b) for a, b in g[k].items()})
    print("moved:", [(e["sym"], e["pub"], e["moved"]) for e in E if "moved" in e]); print("void:", [e["sym"] for e in E if e.get("void")]); print("a second file of the same day that contradicts the first:", CLASH); print("\nCOMPLETENESS PROBLEMS:"); [print("  ", x) for x in replay(E)]


if __name__ == "__main__": dict(events=show, run=main)[sys.argv[1]]()
