"""Cross-sectional / time-series signal research on NSE stock+index FUTURES (official EOD bhavcopy).

Stage 1 asks only: does a signal rank next-H-day returns after realistic costs, with enough statistical
confidence? No position caps here (see PROMPT §6 — stage 2 would apply them if anything survives).

Conventions (fixed in backtests/TRIALS.md pre-registration before any run):
- Decision at the close of day t using data up to t. Entry at the close of day t+lag (lag=1 main, 0 stress).
- Hold H trading days, exit at close. Same futures contract at entry and exit: nearest expiry that is at
  least 3 calendar days after the exit day (never trade into expiry week / physical settlement).
- Universe on day t: top N by trailing-20-day mean traded value (rupees), data up to t only.
- Long top Q / short bottom Q, equal weight; period return per Rs1 of gross exposure = 0.5*(mean long net + mean short net).
- Costs: real charges from src/backtest/costs.py (1 lot, 4 sides' worth) + slippage `slip_bps` per side.
- A leg is dropped (counted) if the underlying moved > 12% in one day inside its hold window
  (possible corporate action in the price series; real >12% news days are dropped too — noted bias).
"""
from __future__ import annotations
import glob, gzip, csv, math, random, datetime as dt
import numpy as np
import pandas as pd
from src.backtest.costs import charges


def load_fut(start: str, end: str, path: str = "data/raw/fo_fut"):
    rows = []
    for p in sorted(glob.glob(f"{path}/2*.csv.gz")):
        d = p.split("/")[-1][:8]; d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        if start <= d <= end:
            with gzip.open(p, "rt") as f:
                rows.extend(csv.DictReader(f))
    df = pd.DataFrame(rows)
    for c in ["ClsPric", "UndrlygPric", "OpnIntrst", "TtlTrfVal", "NewBrdLotQty", "TtlTradgVol"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["exp"] = pd.to_datetime(df["XpryDt"]).map(dt.datetime.toordinal)
    df["day"] = df["TradDt"]
    return df


class Panel:
    """Wide matrices (days x symbols) + contract close lookup."""
    def __init__(self, df: pd.DataFrame):
        self.days = sorted(df["day"].unique())
        g = df.groupby(["day", "TckrSymb"])
        self.spot = g["UndrlygPric"].first().unstack().reindex(self.days)
        self.oi = g["OpnIntrst"].sum().unstack().reindex(self.days)
        self.tv = g["TtlTrfVal"].sum().unstack().reindex(self.days)
        self.syms = list(self.spot.columns)
        near = df.sort_values(["day", "TckrSymb", "exp"]).groupby(["day", "TckrSymb"]).first()
        self.near_cls = near["ClsPric"].unstack().reindex(self.days)
        self.near_exp = near["exp"].unstack().reindex(self.days)
        self.cls = {(r.day, r.TckrSymb, r.exp): r.ClsPric for r in df.itertuples()}
        self.lot = {(r.day, r.TckrSymb): r.NewBrdLotQty for r in df.drop_duplicates(["day", "TckrSymb"]).itertuples()}
        self.contracts = df.groupby(["day", "TckrSymb"])["exp"].apply(lambda s: sorted(set(s))).to_dict()
        self.dayord = {d: dt.date.fromisoformat(d).toordinal() for d in self.days}


def signals(P: Panel) -> dict[str, pd.DataFrame]:
    s = P.spot; lr = np.log(s / s.shift(1))
    oi = P.oi
    basis = (P.near_cls / s - 1) * 365.0 / (P.near_exp - pd.Series(P.dayord).reindex(P.days).values[:, None]).clip(lower=1)
    z = lambda x: x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1), axis=0)
    ret5 = s / s.shift(5) - 1
    doi5 = oi / oi.shift(5) - 1
    return {
        "REV1 (-ret1d), H=3": -(s / s.shift(1) - 1),
        "REV5 (-ret5d), H=5": -ret5,
        "MOM20 (ret t-20..t-1), H=10": s.shift(1) / s.shift(21) - 1,
        "MOM60 (ret t-60..t-5), H=20": s.shift(5) / s.shift(65) - 1,
        "OIPRICE (ret5d, sign by dOI5d), H=5": ret5.where(doi5 > 0, -ret5),
        "BASIS (-z annualised basis), H=5": -z(basis),
        "LOWVOL (-vol20), H=20": -(lr.rolling(20).std()),
    }


HOLD = {"REV1 (-ret1d), H=3": 3, "REV5 (-ret5d), H=5": 5, "MOM20 (ret t-20..t-1), H=10": 10,
        "MOM60 (ret t-60..t-5), H=20": 20, "OIPRICE (ret5d, sign by dOI5d), H=5": 5,
        "BASIS (-z annualised basis), H=5": 5, "LOWVOL (-vol20), H=20": 20}


def universe(P: Panel, n: int) -> pd.DataFrame:
    adv = P.tv.rolling(20, min_periods=15).mean()
    rank = adv.rank(axis=1, ascending=False)
    return rank <= n


def leg(P: Panel, sym, side, e_i, x_i, rates, slip_bps, jump=0.12):
    """One futures leg. Returns (net_return, gross_return) or None if not tradable (never guessed)."""
    de, dx = P.days[e_i], P.days[x_i]
    xo = P.dayord[dx]
    ok = [e for e in P.contracts.get((de, sym), []) if e - xo >= 3]
    if not ok:
        return None
    E = ok[0]
    pe, px = P.cls.get((de, sym, E)), P.cls.get((dx, sym, E))
    if not pe or not px or pe <= 0 or px <= 0 or np.isnan(pe) or np.isnan(px):
        return None
    sp = P.spot[sym].iloc[e_i:x_i + 1].values
    if np.any(np.abs(np.diff(np.log(sp))) > jump):
        return None
    lot = P.lot.get((de, sym), 0)
    if not lot or np.isnan(lot):
        return None
    sl = slip_bps / 1e4
    if side > 0:
        pe_eff, px_eff = pe * (1 + sl), px * (1 - sl)
        c = charges("buy", "future", pe_eff, int(lot), rates)["total"] + charges("sell", "future", px_eff, int(lot), rates)["total"]
    else:
        pe_eff, px_eff = pe * (1 - sl), px * (1 + sl)
        c = charges("sell", "future", pe_eff, int(lot), rates)["total"] + charges("buy", "future", px_eff, int(lot), rates)["total"]
    gross = side * (px / pe - 1)
    net = side * (px_eff / pe_eff - 1) - c / (pe * lot)
    return net, gross


def run_signal(P, sig: pd.DataFrame, uni: pd.DataFrame, H, Q, lag, rates, slip_bps, i0, i1, offset=0, shuffle_seed=None):
    """Rebalance every H days from i0+offset to i1 (decision index t). Returns list of period dicts."""
    rng = random.Random(shuffle_seed) if shuffle_seed is not None else None
    out = []; dropped = 0
    t = i0 + offset
    while t + lag + H <= i1:
        row = sig.iloc[t].where(uni.iloc[t]).dropna()
        if len(row) >= 2 * Q:
            if rng is not None:
                vals = list(row.values); rng.shuffle(vals); row = pd.Series(vals, index=row.index)
            srt = row.sort_values()
            shorts, longs = list(srt.index[:Q]), list(srt.index[-Q:])
            L = [leg(P, s, +1, t + lag, t + lag + H, rates, slip_bps) for s in longs]
            S = [leg(P, s, -1, t + lag, t + lag + H, rates, slip_bps) for s in shorts]
            dropped += sum(x is None for x in L + S)
            L = [x for x in L if x]; S = [x for x in S if x]
            if L and S:
                net = 0.5 * (np.mean([x[0] for x in L]) + np.mean([x[0] for x in S]))
                gross = 0.5 * (np.mean([x[1] for x in L]) + np.mean([x[1] for x in S]))
                out.append(dict(t=P.days[t], net=net, gross=gross, nl=len(L), ns=len(S)))
        t += H
    return out, dropped


def stats(periods, H):
    if len(periods) < 3:
        return dict(n=len(periods))
    r = np.array([p["net"] for p in periods]); g = np.array([p["gross"] for p in periods])
    sd = r.std(ddof=1)
    return dict(n=len(r), mean_bps=r.mean() * 1e4, gross_bps=g.mean() * 1e4, t=(r.mean() / (sd / math.sqrt(len(r)))) if sd > 0 else float("nan"),
                hit=float((r > 0).mean()), sharpe=(r.mean() / sd * math.sqrt(252 / H)) if sd > 0 else float("nan"),
                worst_bps=r.min() * 1e4)
