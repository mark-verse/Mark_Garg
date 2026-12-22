"""Diagnosis of every intraday rule on the windows already opened. Portfolio trades (Stage B), charges case A."""
import csv, itertools, pickle, statistics, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from src.backtest import orb, intraday_alt as ia
from src.backtest.orb_data import load_stock
from src.core.costs import equity_intraday_charges as chg
from src.research import run_orb, run_s11, run_s12, run_s13, panel
from src.research.run_orb import RATES, CAPITAL, RISK, stage_b
from src.research.diag_common import *
GAPS = {"gap1": dict(G=.01), "gap2": dict(G=.02), "gap3": dict(G=.03), **run_s11.GRID}


def after(bars, p, target):
    """What the real one-minute bars did after the stop bar, same day."""
    if p.exit_reason not in ("stop", "gap_stop"): return None
    raw_e, px = p.entry_px / (1 + p.side * orb.SLIP), bars[-1][3]; hit = None if target is None else False; back = False
    for o, h, l, c in bars[p.exit_idx + 1:]:
        fav = h if p.side > 0 else l
        if (fav - raw_e) * p.side >= 0: back = True
        if target is not None and (fav - target) * p.side >= 0: hit, px = True, (o if (o - target) * p.side > 0 else target); break
    return dict(hit=hit, back=back, px=px)


def one(sym):
    days, _ = load_stock(sym); prev = prev_d = None; out = defaultdict(list); gaps = {}
    for d in sorted(days):
        b = days[d]; ok = prev is not None and (date.fromisoformat(d) - date.fromisoformat(prev_d)).days <= 5; pv = prev if ok else None
        w = "train" if d <= run_orb.SPLIT else "test"; p, _ = orb.plan_day(b, 0.005)
        if p: out[("ORB", w)].append((d, p, after(b, p, None)))
        if w == "train":
            p, _ = ia.plan_open_extreme(b)
            if p: out[("open_extreme", w)].append((d, p, after(b, p, None)))
            if ok and not ia.looks_like_corporate_action(pv, b[0][0]): gaps[d] = b[0][0] / pv - 1
            if ok and abs(b[0][0] / pv - 1) >= .01:
                for n, k in GAPS.items():
                    p, _ = ia.plan_gap_fade(b, pv, **k)
                    if p: out[(n, w)].append((d, p, after(b, p, b[0][0] + p.side * k.get("target_frac", 1.0) * abs(b[0][0] - pv))))
                for g in (2, 3):
                    p = run_s12.plan_confirm(b, pv, g / 100)
                    if p: out[(f"F_CONFIRM_G{g}", w)].append((d, p, after(b, p, b[0][0] + p.side * abs(b[0][0] - pv))))
        prev, prev_d = b[-1][3], d
    return sym, dict(out), gaps


def split(p, q, cf, **k):
    s = p.side; re, rx = p.entry_px / (1 + s * orb.SLIP), p.exit_px / (1 - s * orb.SLIP); a, b = ("buy", "sell") if s > 0 else ("sell", "buy"); x, y = chg(a, p.entry_px, q, RATES), chg(b, p.exit_px, q, RATES)
    parts = {c: x[c] + y[c] for c in x if c != "total"}; net = (p.exit_px - p.entry_px) * q * s - x["total"] - y["total"]
    t = dict(gross0=(rx - re) * q * s, slip=((p.entry_px - re) + (rx - p.exit_px)) * s * q, parts=parts, net=net, notional=q * p.entry_px, stopped=cf is not None, **k)
    if cf: xp = cf["px"] * (1 - s * orb.SLIP); t.update(hit=cf["hit"], back=cf["back"], cf_net=(xp - p.entry_px) * q * s - x["total"] - chg(b, xp, q, RATES)["total"])
    return t


def portfolio(items):
    plans, cfs = defaultdict(list), {}
    for sym, d, p, cf in items: plans[d].append((sym, p)); cfs[(d, sym)] = (p, cf)
    B, _ = stage_b(plans, RATES); T = [split(cfs[(t["date"], t["symbol"])][0], t["qty"], cfs[(t["date"], t["symbol"])][1], date=t["date"], sym=t["symbol"], side=t["side"]) for t in B]
    assert abs(sum(t["net"] for t in B) - sum(t["net"] for t in T)) < 0.01; return T


def every(items):
    T = []
    for sym, d, p, cf in items:
        q = orb.size(p, RISK, CAPITAL)
        if q >= 1: T.append(split(p, q, cf, date=d, sym=sym, side=p.side))
    return T


def bigmove():
    U60 = open("data/ref/s12_universe_60.txt").read().split(); N40 = open("data/ref/s15_new40.txt").read().split(); T = []; stop, k = run_s13.VAR["s0.5_k1"]
    for syms, lab in ((U60, "u60"), (N40, "n40")):
        S = run_s13.signals(panel.build(syms), "2021-01-01", "2026-12-18"); X = []
        for d, g in S.groupby("date", sort=True):
            r = next(g.head(k).itertuples()); side = 1 if r.z > 0 else -1; b = [tuple(v) for v in run_s13.bars(r.sym, r.row)]; p = run_s13.plan(b, side, stop * r.atr, orb.SLIP)
            if p is None: continue
            q = min(int(RISK // p.stop_dist), int(CAPITAL / k // p.entry_px))
            if q >= 1 and q * p.entry_px >= run_s13.MIN_ORDER: X.append(split(p, q, after(b, p, None), date=d, sym=r.sym, side=side))
        T.append((f"Big move ({lab}, 2021-26)", X))
    return T


if __name__ == "__main__":
    syms = open("data/ref/s15_all100.txt").read().split(); u20 = set(open("data/ref/s8_universe_20.txt").read().split()); V = defaultdict(list); G = defaultdict(dict); order = [r["symbol"] for r in csv.DictReader(open("data/ref/nifty100_universe.csv"))]
    with ProcessPoolExecutor(4) as ex: R = {s: (o, g) for s, o, g in ex.map(one, syms)}
    for s in order:
        if s not in R: continue
        for key, L in R[s][0].items(): V[key] += [(s, d, p, cf) for d, p, cf in L]
    for s in syms:
        for d, x in R[s][1].items(): G[d][s] = x
    med = {d: statistics.median(g.values()) for d, g in G.items()}; top = {d: max(g, key=lambda s: (abs(g[s]), s)) for d, g in G.items()}
    for g in (2, 3):
        for s, d, p, cf in V[(f"gap{g}", "train")]:
            x = G[d].get(s)
            if x is None: continue
            for n, ok in (("F_MKT", abs(med[d]) >= .005 and med[d] * x > 0), ("F_IDIO", abs(x - med[d]) >= g / 100), ("F_TOP1", s == top[d])):
                if ok: V[(f"{n}_G{g}", "train")].append((s, d, p, cf))
    names = {"ORB": "Opening-range breakout", "gap1": "Gap fade 1%", "gap2": "Gap fade 2%", "gap3": "Gap fade 3%", "open_extreme": "Open = low/high"}; main = {names[n]: portfolio(V[(n, "train")]) for n in names}
    main["ORB 2025-26 test (20 stocks)"] = portfolio([i for i in V[("ORB", "test")] if i[0] in u20]); main.update(bigmove())
    pickle.dump(main, open(sys.argv[1], "wb")); print("PORTFOLIO TRADES, 100 stocks 2021-2024 unless stated"); report([block(k, T) for k, T in main.items()])
    print("\nEVERY SIGNAL (no portfolio limits)"); report([block(names[n], every(V[(n, "train")])) for n in names])
    rest = [n for n, w in V if w == "train" and n not in names]; print("\nALL OTHER VARIANTS, portfolio"); O = [block(n, portfolio(V[(n, "train")])) for n in sorted(rest)]; report(O)
    print("other variants:", len(O), "| gross > 0:", sum(o["gross"] > 0 for o in O), "| net > 0:", sum(o["net"] > 0 for o in O), "| gross t >= 2:", sum(o["t_gross"] >= 2 for o in O))
