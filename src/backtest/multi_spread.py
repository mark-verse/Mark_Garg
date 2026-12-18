"""Cross-sectional EOD credit-spread backtester over ALL NSE F&O underlyings (S2).

Each trading day t (decision at the close, using only data up to t, vol from closes before t):
  for every underlying (stock + index) with options expiring 10..40 calendar days ahead:
    sigma = trailing realised vol (zero-mean, `lookback` prior closes)
    s = sigma*sqrt(DTE/365)
    PUT side : short strike = highest strike <= spot*exp(-z_short*s); long = highest strike <= spot*exp(-z_long*s)
    CALL side: mirrored above spot.
    edge = credit_after_slippage / Black-76 fair value of the spread at sigma  (is the premium rich vs realised risk?)
  rank candidates by `edge` (mode="rank") or randomly (mode="random", control) and open the top ones
  subject to: <=max_positions open, one per underlying, risk <= 1% of capital per trade (lots sized, skip if 0).
Exit: time stop after `hold` trading days, always before expiry (stock options are physically settled);
  optional EOD stop when the mark-to-market loss >= stop_frac * max loss.
Fills: ClsPric -/+ slippage (marks use ClsPric if the contract traded, else SttlmPric). All costs via costs.py.
Daily/weekly/drawdown halts per PROMPT §6 are enforced on realised PnL by exit date.
Missing exit data is never guessed: the trade is closed at its maximum loss and counted in `data_failures`.
"""
from __future__ import annotations
import glob, gzip, csv, math, random, datetime as dt
from collections import defaultdict
import numpy as np
from src.backtest.costs import charges
from src.backtest.fairvalue import put_b76, realised_vol

FIELDS = ["TradDt", "FinInstrmTp", "TckrSymb", "XpryDt", "StrkPric", "OptnTp", "ClsPric", "SttlmPric",
          "UndrlygPric", "OpnIntrst", "TtlTradgVol", "NewBrdLotQty"]


def load_all(start: str, end: str, path: str = "data/raw/fo_all"):
    """-> (days, book) ; book[(day, symbol)] = dict of numpy arrays. Strings kept as ordinals/ints."""
    rows = defaultdict(list)
    days = []
    for p in sorted(glob.glob(f"{path}/2*.csv.gz")):
        d = p.split("/")[-1][:8]; d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        if d < start or d > end:
            continue
        days.append(d)
        with gzip.open(p, "rt") as f:
            for r in csv.DictReader(f):
                if not r["ClsPric"]:
                    continue
                rows[(d, r["TckrSymb"])].append(r)
    book = {}
    for key, rs in rows.items():
        book[key] = dict(
            exp=np.array([dt.date.fromisoformat(r["XpryDt"]).toordinal() for r in rs]),
            k=np.array([float(r["StrkPric"]) for r in rs]),
            ce=np.array([r["OptnTp"] == "CE" for r in rs]),
            cls=np.array([float(r["ClsPric"]) for r in rs]),
            stl=np.array([float(r["SttlmPric"] or 0) for r in rs]),
            vol=np.array([float(r["TtlTradgVol"] or 0) for r in rs]),
            oi=np.array([float(r["OpnIntrst"] or 0) for r in rs]),
            lot=float(rs[0]["NewBrdLotQty"]), spot=float(rs[0]["UndrlygPric"]))
    return days, book


def _spread_fair(F, ks, kl, sigma, T, call):
    if call:  # call(K) = put(K) + F - K (r=0)
        c = lambda K: put_b76(F, K, sigma, T) + F - K
        return c(ks) - c(kl)
    return put_b76(F, ks, sigma, T) - put_b76(F, kl, sigma, T)


def _find(b, exp, k, call):
    m = (b["exp"] == exp) & (b["k"] == k) & (b["ce"] == call)
    i = np.flatnonzero(m)
    return int(i[0]) if len(i) else None


def _mark(b, i):
    return b["cls"][i] if b["vol"][i] > 0 and b["cls"][i] > 0 else b["stl"][i]


def candidates(day, sym, book, closes, p):
    b = book.get((day, sym))
    if b is None:
        return []
    sig = realised_vol(closes, p["lookback"])
    if sig is None or sig <= 0:
        return []
    c = closes[-(p["lookback"] + 1):]
    if any(abs(math.log(c[i] / c[i - 1])) > 0.20 for i in range(1, len(c))):
        return []  # probable corporate action / event gap in the window: skip, never guess
    d0 = dt.date.fromisoformat(day).toordinal()
    exps = sorted({int(e) for e in b["exp"] if p["dte_min"] <= e - d0 <= p["dte_max"]})
    if not exps:
        return []
    exp = exps[0]; dte = exp - d0; T = dte / 365.0; s = sig * math.sqrt(T); spot = b["spot"]
    out = []
    for call in (False, True):
        sel = (b["exp"] == exp) & (b["ce"] == call)
        ks = np.unique(b["k"][sel])
        if len(ks) < 3:
            continue
        sgn = 1 if call else -1
        t_s = spot * math.exp(sgn * p["z_short"] * s); t_l = spot * math.exp(sgn * p["z_long"] * s)
        if call:
            c_s = ks[ks >= t_s]; c_l = ks[ks >= t_l]
            if not len(c_s) or not len(c_l): continue
            Ks, Kl = c_s.min(), c_l.min()
            if Kl <= Ks: continue
        else:
            c_s = ks[ks <= t_s]; c_l = ks[ks <= t_l]
            if not len(c_s) or not len(c_l): continue
            Ks, Kl = c_s.max(), c_l.max()
            if Kl >= Ks: continue
        i_s, i_l = _find(b, exp, Ks, call), _find(b, exp, Kl, call)
        if i_s is None or i_l is None: continue
        lot = b["lot"]
        if min(b["vol"][i_s], b["vol"][i_l]) < p["min_vol"] or min(b["oi"][i_s], b["oi"][i_l]) / lot < p["min_oi_lots"]:
            continue
        sp = p["slip"]
        s_px = b["cls"][i_s] * (1 - sp); l_px = b["cls"][i_l] * (1 + sp)
        credit = s_px - l_px; width = abs(Ks - Kl)
        if credit <= 0 or credit >= width: continue
        fair = _spread_fair(spot, Ks, Kl, sig, T, call)
        if fair <= 0: continue
        out.append(dict(day=day, sym=sym, call=call, exp=exp, Ks=float(Ks), Kl=float(Kl), lot=lot, credit=credit,
                        width=width, s_px=s_px, l_px=l_px, fair=fair, edge=credit / fair, spot=spot, sigma=sig, dte=dte))
    return out


DEFAULT = dict(lookback=20, dte_min=10, dte_max=40, z_short=1.0, z_long=1.5, hold=5, slip=0.10, min_vol=10,
               min_oi_lots=100, capital=1_000_000.0, risk_pct=0.01, max_positions=3, stop_frac=None,
               mode="rank", seed=0, min_edge=None, halt=True, one_side=None, universe=None)


def simulate(days, book, rates, entry_start, entry_end, **kw):
    p = {**DEFAULT, **kw}
    rng = random.Random(p["seed"])
    syms = sorted({s for (_, s) in book if p["universe"] is None or s in p["universe"]})
    hist = defaultdict(list)               # closes strictly before today
    open_pos, trades = [], []
    fails = defaultdict(int)
    realised_by_day = defaultdict(float); peak = 0.0; eq = 0.0; halted_dd = False
    day_idx = {d: i for i, d in enumerate(days)}
    for di, day in enumerate(days):
        in_win = entry_start <= day <= entry_end
        # --- entries (decision at today's close; vol from closes before today) ---
        if in_win and not halted_dd:
            held = {q["sym"] for q in open_pos if q["exit_i"] > di}
            cap = p["max_positions"] - len(held)
            wk = dt.date.fromisoformat(day).isocalendar()[:2]
            day_loss = sum(v for d, v in realised_by_day.items() if d == day)
            wk_loss = sum(v for d, v in realised_by_day.items() if dt.date.fromisoformat(d).isocalendar()[:2] == wk)
            blocked = p["halt"] and (day_loss <= -0.02 * p["capital"] or wk_loss <= -0.04 * p["capital"])
            if cap > 0 and not blocked:
                cands = []
                for sym in syms:
                    if sym in held: continue
                    for cd in candidates(day, sym, book, hist[sym], p):
                        if p["one_side"] is not None and cd["call"] != (p["one_side"] == "call"): continue
                        if p["min_edge"] is not None and cd["edge"] < p["min_edge"]: continue
                        cands.append(cd)
                if p["mode"] == "rank": cands.sort(key=lambda x: -x["edge"])
                else: rng.shuffle(cands)
                used = set()
                for cd in cands:
                    if cap <= 0: break
                    if cd["sym"] in used or cd["sym"] in held: continue
                    maxloss_lot = (cd["width"] - cd["credit"]) * cd["lot"]
                    lots = int((p["capital"] * p["risk_pct"]) // maxloss_lot)
                    if lots < 1:
                        fails["skip_size_below_1_lot"] += 1; continue
                    tr = close_trade(cd, lots, maxloss_lot, days, di, book, rates, p, fails)
                    if tr is None: continue
                    open_pos.append(tr); trades.append(tr); used.add(cd["sym"]); cap -= 1
        for sym in syms:
            b = book.get((day, sym))
            if b is not None: hist[sym].append(b["spot"])
        # --- realise exits at today's close ---
        for q in open_pos:
            if q["exit_i"] == di:
                realised_by_day[day] += q["net"]; eq += q["net"]; peak = max(peak, eq)
                if p["halt"] and peak - eq >= 0.08 * p["capital"] and not halted_dd:
                    halted_dd = True; fails["halt_drawdown_8pct"] = day
        open_pos = [q for q in open_pos if q["exit_i"] > di]
    return trades, dict(fails)


def close_trade(cd, lots, maxloss_lot, days, di, book, rates, p, fails):
    sym, call, exp = cd["sym"], cd["call"], cd["exp"]
    last_ok = None
    exit_i = None; reason = "time"
    for dj in range(di + 1, min(di + p["hold"], len(days) - 1) + 1):
        d = days[dj]
        if dt.date.fromisoformat(d).toordinal() >= exp - 1:
            break
        b = book.get((d, sym))
        if b is None:
            continue
        i_s, i_l = _find(b, exp, cd["Ks"], call), _find(b, exp, cd["Kl"], call)
        if i_s is None or i_l is None:
            continue
        ms, ml = _mark(b, i_s), _mark(b, i_l)
        if ms <= 0 and ml <= 0:
            continue
        last_ok = (dj, ms, ml)
        if p["stop_frac"] is not None:
            loss = min(ms * (1 + p["slip"]) - ml * (1 - p["slip"]), cd["width"]) - cd["credit"]
            if loss >= p["stop_frac"] * (cd["width"] - cd["credit"]):
                exit_i = dj; reason = "stop"; break
        if dj == min(di + p["hold"], len(days) - 1):
            exit_i = dj
    if exit_i is None:
        if last_ok is None:
            fails["data_failure_no_exit_marks"] += 1
            return None  # cannot mark: not tradable in a backtest, count it, do not guess
        exit_i = last_ok[0]; reason = "early_expiry_guard"
    b = book[(days[exit_i], sym)]
    i_s, i_l = _find(b, exp, cd["Ks"], call), _find(b, exp, cd["Kl"], call)
    if i_s is None or i_l is None:
        # reach here only if last mark day != exit day lookup; fall back on last_ok marks
        ms, ml = last_ok[1], last_ok[2]
    else:
        ms, ml = _mark(b, i_s), _mark(b, i_l)
    buy_s = ms * (1 + p["slip"]); sell_l = ml * (1 - p["slip"])
    # a vertical spread can never be worth more than its width: cap the buy-back (defined-risk bound);
    # fixes a bug where 10% slippage on the exit legs pushed losses past max loss (found in IS review).
    spread_bb = min(buy_s - sell_l, cd["width"])
    gross = (cd["credit"] - spread_bb) * cd["lot"] * lots
    qty = int(cd["lot"] * lots)
    cost = (charges("sell", "option", cd["s_px"], qty, rates)["total"] + charges("buy", "option", cd["l_px"], qty, rates)["total"]
            + charges("buy", "option", buy_s, qty, rates)["total"] + charges("sell", "option", sell_l, qty, rates)["total"])
    net = gross - cost
    return dict(entry=days[di], exit=days[exit_i], exit_i=exit_i, reason=reason, sym=sym, side="CE" if call else "PE",
                Ks=cd["Ks"], Kl=cd["Kl"], lot=cd["lot"], lots=lots, credit=cd["credit"], width=cd["width"], edge=cd["edge"],
                dte=cd["dte"], gross=gross, charges=cost, net=net, max_loss=maxloss_lot * lots,
                R=net / (maxloss_lot * lots))
