"""Panel of per-stock-day features known at the time of use, for the event study and S13. Everything price-based is Angel minute data; events are NSE records.
Rows: usable stock-days whose previous trading day exists. No filtering by outcome."""
import glob, os
from datetime import date
import numpy as np, pandas as pd
from src.data import nse_events as E
ROOT = "data/raw/cache"          # S19 points this at the copy that ends before the locked window
IDX = [0, 5, 6, 15, 30, 60, 90, 120, 180, 195, 240, 300, 329]        # bar OPEN prices sampled


def stock_panel(s):
    z = np.load(f"{ROOT}/{s}.npz"); px, vol, D = z["px"], z["vol"], z["dates"]
    ad, ac = z["all_dates"], z["all_close"]; pos = {d: i for i, d in enumerate(ad)}
    act, res = E.actions().get(s, {}), sorted(E.results_days().get(s, {}))
    hi, lo, cl = px[:, :, 1].max(1), px[:, :, 2].min(1), px[:, -1, 3]
    n = len(D); f = dict(date=D, sym=[s] * n, row=np.arange(n))
    prev = np.array([ac[pos[d] - 1] if pos[d] > 0 else np.nan for d in D]); pd_ = [ad[pos[d] - 1] if pos[d] > 0 else "" for d in D]
    f["prev"] = prev; f["prev_date"] = pd_
    f["stale"] = [(date.fromisoformat(d) - date.fromisoformat(p)).days > 5 if p else True for d, p in zip(D, pd_)]
    a = [act.get(d) for d in D]
    f["div"] = [0.0 if x is None else (np.nan if x["div"] is None else x["div"]) for x in a]
    f["exday"] = [x is not None and (x["div"] is None or x["div"] > 0) for x in a]
    f["ca"] = [x is not None and (x["factor"] != 1 or x["other"]) for x in a]
    # OFFICIAL gap: NSE raw open vs NSE raw previous close, less the dividend, divided by the bonus/split factor (never Angel's scale, which is only partly adjusted)
    R = E.raw_prices().get(s, {}); rg = []
    for d, p, x in zip(D, pd_, a):
        q, y = R.get(d), R.get(p)
        if not q or not y or q[1] <= 0 or y[2] <= 0 or abs(q[0] / y[2] - 1) > 0.001: rg.append(np.nan); continue      # missing day or previous close mismatch
        fac = x["factor"] if x else 1.0
        if x and (x["div"] is None or x["other"]): rg.append(np.nan); continue
        v = q[1] / ((y[2] - (x["div"] if x else 0.0)) / fac) - 1
        rg.append(v if abs(v) <= 0.20 else np.nan)                                                                    # e.g. a rescheduled ex-date
    f["gap"] = rg
    # results news since the previous close: a results board meeting held on the previous trading day .. the day before today; today's meeting flagged separately
    r = set(res); f["res_prev"] = [any(p <= m < d for m in res) if p else False for d, p in zip(D, pd_)]; f["res_today"] = [d in r for d in D]
    tr = pd.Series(hi - lo) / px[:, 0, 0]; f["atr"] = tr.rolling(14, min_periods=10).mean().shift(1).to_numpy()
    v5 = pd.Series(vol[:, :5].sum(1)); f["rvol5"] = (v5 / v5.rolling(14, min_periods=10).mean().shift(1)).to_numpy()
    v15 = pd.Series(vol[:, :15].sum(1)); f["rvol15"] = (v15 / v15.rolling(14, min_periods=10).mean().shift(1)).to_numpy()
    f["turn"] = pd.Series((vol * px[:, :, 3]).sum(1)).rolling(14, min_periods=10).mean().shift(1).to_numpy()
    for i in IDX: f[f"o{i}"] = px[:, i, 0]
    f["hi5"], f["lo5"] = px[:, :5, 1].max(1), px[:, :5, 2].min(1); f["hi15"], f["lo15"] = px[:, :15, 1].max(1), px[:, :15, 2].min(1)
    f["c4"], f["c14"], f["cl"] = px[:, 4, 3], px[:, 14, 3], cl
    pc = (px[:, :, 1:4].mean(2) * vol).cumsum(1) / np.maximum(vol.cumsum(1), 1)
    for i in (30, 60, 120): f[f"vwap{i}"] = pc[:, i - 1]
    f["ret5d"] = [ac[pos[d] - 1] / ac[pos[d] - 6] - 1 if pos[d] >= 6 else np.nan for d in D]
    return pd.DataFrame(f)


def build(syms):
    P = pd.concat([stock_panel(s) for s in syms], ignore_index=True)
    P.loc[P.stale, "gap"] = np.nan; P["gap_raw"] = P.o0 / P.prev - 1
    P["prev_adj"] = P.o0 / (1 + P.gap)                         # adjusted previous close on Angel's scale of the day
    hole = (P.date >= "2022-03-01") & (P.date <= "2022-12-31")  # NSE bulletins carry an empty board-meeting list here: news status UNKNOWN
    P["news_known"] = ~hole
    for i in (0, 6, 15, 30, 60, 120): P[f"m{i}"] = (P[f"o{i}"] / P.o0 - 1).groupby(P.date).transform("median")
    P["mgap"] = P.gap.groupby(P.date).transform("median")
    return P
