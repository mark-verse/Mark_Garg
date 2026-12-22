"""Exploratory event study, 2021-2023 ONLY (2024 = confirmation, 2025-26 = untouched test). GROSS bps per signal, entry at a bar open, exit 15:14 close; no stops,
no slippage, no costs. t-stats use daily means (signals on one day are not independent). Everything computed is printed."""
import sys
import numpy as np, pandas as pd
from src.research import panel
P = panel.build(open("data/ref/s12_universe_60.txt").read().split())
P = P[(P.date >= "2021-02-01") & (P.date <= sys.argv[1] if len(sys.argv) > 1 else P.date <= "2023-12-31")].copy()
old = set(open("data/ref/s8_universe_20.txt").read().split()); P["old"] = P.sym.isin(old); Y = P.date.str[:4]


def rep(label, side, ei, mask):
    m = mask & (side != 0) & side.notna()
    r = side[m] * (P.cl[m] / P[f"o{ei}"][m] - 1) * 1e4; mk = (P.cl / P[f"o{ei}"] - 1).groupby(P.date).transform("mean")[m] * 1e4 * side[m]
    if len(r) < 60: print(f"{label:58s} n={len(r)} too few"); return
    dm = r.groupby(P.date[m]).mean(); t = dm.mean() / dm.std() * np.sqrt(len(dm))
    print(f"{label:58s} n={len(r):6d} days={len(dm):4d} mean={r.mean():6.1f}bp t={t:5.1f} rel={(r-mk).mean():6.1f} win={(r>0).mean():.0%} | "
          f"old={r[P.old[m]].mean():6.1f} new={r[~P.old[m]].mean():6.1f} | " + " ".join(f"{y}:{r[Y[m]==y].mean():6.1f}" for y in sorted(Y[m].unique())))


S = np.sign; g = P.gap; news = P.res_prev & P.news_known; quiet = ~P.res_prev & ~P.res_today & P.news_known
print("rows", len(P), "| results-news days", int(news.sum()), "| ex-dividend", int(P.exday.sum()), "| split/bonus/other", int(P.ca.sum()), "| gap undefined", int(g.isna().sum()))
print("\n# 1 GAP: + = continuation (trade WITH the gap), entry 09:21"); 
for a, b in ((.005, .01), (.01, .02), (.02, .03), (.03, .5)):
    for nm, k in (("results news", news), ("no news", quiet)): rep(f"gap {a:.1%}-{b:.0%} {nm}", S(g), 6, (g.abs() >= a) & (g.abs() < b) & k)
print("\n# 2 STOCKS IN PLAY: direction of first 5-min candle, entry 09:21, by opening relative volume")
s5 = S(P.c4 - P.o0)
for a, b in ((0, .7), (.7, 1.3), (1.3, 2), (2, 3), (3, 5), (5, 99)): rep(f"rvol5 {a}-{b}", s5, 6, (P.rvol5 >= a) & (P.rvol5 < b))
print("\n# 3 same, direction of the first 15 minutes, entry 09:30"); s15 = S(P.c14 - P.o0)
for a, b in ((0, .7), (.7, 1.3), (1.3, 2), (2, 3), (3, 5), (5, 99)): rep(f"rvol15 {a}-{b}", s15, 15, (P.rvol15 >= a) & (P.rvol15 < b))
print("\n# 4 MOVE SINCE PREV CLOSE in ATR units, + = momentum")
for i in (15, 30, 60, 120):
    z = (P[f"o{i}"] / P.prev_adj - 1).where(g.notna()) / P.atr
    for a, b in ((.25, .5), (.5, 1), (1, 1.5), (1.5, 9)): rep(f"t={i}min |z| {a}-{b}", S(z), i, (z.abs() >= a) & (z.abs() < b))
print("\n# 5 MOVE SINCE OPEN RELATIVE TO MARKET in ATR units, + = momentum")
for i in (15, 30, 60, 120):
    z = (P[f"o{i}"] / P.o0 - 1 - P[f"m{i}"]) / P.atr
    for a, b in ((.25, .5), (.5, .75), (.75, 9)): rep(f"t={i}min |rel z| {a}-{b}", S(z), i, (z.abs() >= a) & (z.abs() < b))
print("\n# 6 RESULTS DAY REACTION (meeting yesterday after close): direction so far, by time")
for i in (6, 15, 30, 60): 
    mv = P[f"o{i}"] / P.prev_adj - 1; rep(f"results t={i} |move|>=1%", S(mv), i, news & (mv.abs() >= .01)); rep(f"results t={i} |move|>=3%", S(mv), i, news & (mv.abs() >= .03))
print("\n# 7 MARKET INTRADAY MOMENTUM: all stocks in direction of the median move since open")
for i in (30, 60, 120):
    for a in (.0025, .005, .01): rep(f"t={i} |market|>={a:.2%}", S(P[f"m{i}"]), i, P[f"m{i}"].abs() >= a)
