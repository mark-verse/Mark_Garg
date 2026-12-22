"""S14 multi-day delivery strategies (rules fixed in backtests/TRIALS.md). python -m src.research.run_s14 train | confirm V.. | test V.."""
import itertools, sys
import numpy as np
from src.research import daily_panel
SLOTS, SLOT, RISK, STOP, SLIP, CAP = 3, 25_000 / 3, 500.0, 0.06, 0.001, 50_000.0
WIN = {"train": ("2017-01-01", "2021-12-31"), "confirm": ("2022-01-01", "2024-12-31"), "test": ("2025-01-01", "2026-12-18")}
VAR = [f"{n}_F{f}" for n in ("MOM126", "MOM252", "BRK", "REV", "PULL", "DRIFT10", "DRIFT40") for f in (0, 1)]


def cost(buy, sell, mult=1.0):
    """Angel One delivery, one buy and one sell order, in Rs."""
    br = sum(max(5.0, min(20.0, 0.001 * x)) for x in (buy, sell)); t = buy + sell; ex = 0.000030699 * t; sebi = t * 10 / 1e7
    return mult * (br + ex + sebi + 0.18 * (br + ex + sebi + 20.0) + 20.0 + 0.001 * t + 0.00015 * buy)


def roll(x, n, f):
    out = np.full_like(x, np.nan); w = np.lib.stride_tricks.sliding_window_view(x, n, axis=0); out[n - 1:] = f(w, axis=-1); return out


class Panel:
    def __init__(s, z):
        s.D = [str(d) for d in z["dates"]]; s.S = z["syms"]; cf = np.cumprod(z["fac"], axis=0); s.raw = z["c"]; s.eq = z["eq"]; s.other = z["other"]
        s.O, s.H, s.L, s.C = (z[k] * cf for k in ("o", "h", "l", "c")); s.DV = z["div"] * cf / z["fac"]; s.cf = cf; s.val = np.nan_to_num(z["val"]); s.med = z["med"]; s.nifty = z["nifty"]
        C = s.C; s.hist = np.cumsum(~np.isnan(C), axis=0); T = len(C)
        liq = np.where((s.raw >= 20) & (s.raw <= 8000) & s.eq & (s.hist >= 252) & ~np.isnan(C), s.med, 0)
        s.U = np.zeros_like(s.eq); idx = np.argsort(-liq, axis=1)[:, :100]; np.put_along_axis(s.U, idx, True, axis=1); s.U &= liq > 0
        with np.errstate(all="ignore"):
            sh = lambda n: np.vstack([np.full((n, C.shape[1]), np.nan), C[:-n]])
            s.r1 = C / sh(1) - 1; s.r5 = C / sh(5) - 1; s.mom = {L: sh(5) / sh(L) - 1 for L in (126, 252)}
            s.ma200, s.ma5 = roll(C, 200, np.mean), roll(C, 5, np.mean); s.hi55 = np.vstack([np.full((1, C.shape[1]), np.nan), roll(C, 55, np.max)[:-1]])
            pc = sh(1); s.atr = roll(np.maximum(s.H, pc) - np.minimum(s.L, pc), 14, np.mean)
            mv = roll(s.val, 60, np.median); s.vr = s.val / np.vstack([np.full((1, C.shape[1]), np.nan), mv[:-1]])
            d = C - pc; up, dn = np.zeros_like(C), np.zeros_like(C)       # Wilder RSI(2)
            for t in range(1, T): x = np.nan_to_num(d[t]); up[t] = (up[t - 1] + np.maximum(x, 0)) / 2; dn[t] = (dn[t - 1] + np.maximum(-x, 0)) / 2
            s.rsi2 = 100 * up / (up + dn)
            m = np.array([np.nanmedian(np.where(s.U[t], s.r1[t], np.nan)) if s.U[t].any() else np.nan for t in range(T)]); s.m1 = m
            s.m5 = np.array([np.nanmedian(np.where(s.U[t], s.r5[t], np.nan)) if s.U[t].any() else np.nan for t in range(T)])
        n = s.nifty; s.bull = np.zeros(T, bool)
        for t in range(200, T): s.bull[t] = n[t] > np.nanmean(n[t - 199:t + 1])


def signal(P, name, t):
    """Ranked candidate columns at the close of day t (best first)."""
    fam, f = name.rsplit("_F", 1); U = P.U[t]
    if f == "1" and not P.bull[t]: return []
    with np.errstate(invalid="ignore"):
        if fam.startswith("MOM"): ok, k = U & (P.mom[int(fam[3:])][t] > 0), -P.mom[int(fam[3:])][t]
        elif fam == "BRK": ok, k = U & (P.C[t] > P.hi55[t]) & (P.vr[t] >= 1.5), -P.vr[t]
        elif fam == "REV": ok, k = U & (P.rsi2[t] < 10) & (P.C[t] > P.ma200[t]), P.rsi2[t]
        elif fam == "PULL": ok, k = U & (P.r5[t] - P.m5[t] <= -0.07) & (P.C[t] > P.ma200[t]), P.r5[t] - P.m5[t]
        else: ok, k = U & (P.r1[t] - P.m1[t] >= 0.05) & (P.vr[t] >= 3), -P.vr[t]
    c = np.where(ok & ~np.isnan(k))[0]; return list(c[np.argsort(k[c], kind="stable")])


def rule_exit(P, name, pos, t):
    fam = name.rsplit("_F", 1)[0]; j, held = pos["j"], t - pos["t0"] + 1
    if fam.startswith("MOM"): return False                    # handled on rebalance days
    if fam == "BRK": return held >= 60
    if fam == "REV": return P.C[t, j] > P.ma5[t, j] or held >= 10
    return held >= {"PULL": 5, "DRIFT10": 10, "DRIFT40": 40}[fam]


def run(P, name, lo, hi, mult=1.0, slip=SLIP, slot=SLOT, stop=STOP):
    T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]; pos, out = [], []; sell, buy = set(), []; mom = name.startswith("MOM")

    def close(p, t, px, why):
        j = p["j"]; b, s_ = p["q"] * p["e"], p["q"] * px * (1 - slip) / p["cf"]
        c = cost(b, s_, mult); out.append(dict(sym=str(P.S[j]), j=j, t0=p["t0"], t1=t, d0=P.D[p["t0"]], d1=P.D[t], buy=b, gross=s_ - b + p["div"], costs=c, net=s_ - b + p["div"] - c, why=why, days=t - p["t0"] + 1)); pos.remove(p)

    for n, t in enumerate(T):
        for p in list(pos):                                    # 1. at the open: dividends for yesterday's holders, planned exits, gap stops
            j = p["j"]; p["div"] += p["q"] * P.DV[t, j] / p["cf"]
            if np.isnan(P.O[t, j]):
                p["miss"] += 1
                if p["miss"] >= 5: close(p, t, p["last"], "delisted")
                continue
            p["miss"] = 0
            if j in sell: close(p, t, P.O[t, j], "rule")
            elif P.O[t, j] <= p["stop"]: close(p, t, P.O[t, j], "gap_stop")
        for j in buy:                                          # 2. new entries at the open
            if len(pos) >= SLOTS: break
            if np.isnan(P.O[t, j]) or P.other[t, j] or any(p["j"] == j for p in pos): continue
            e = P.O[t, j] / P.cf[t, j] * (1 + slip); q = int(min(slot // e, RISK // (e * stop)))
            if q >= 1: pos.append(dict(j=j, t0=t, e=e, q=q, cf=P.cf[t, j], stop=e * (1 - stop) * P.cf[t, j], hi=P.C[t, j], div=0.0, miss=0, last=P.C[t, j]))
        for p in list(pos):                                    # 3. during the day: stop first
            j = p["j"]
            if np.isnan(P.C[t, j]): continue
            p["last"] = P.C[t, j]
            if P.L[t, j] <= p["stop"]: close(p, t, p["stop"], "stop"); continue
            p["hi"] = max(p["hi"], P.C[t, j])
            if name.startswith("BRK") and P.atr[t, j] > 0: p["stop"] = max(p["stop"], p["hi"] - 3 * P.atr[t, j])
            if t + 1 < len(P.D) and P.other[t + 1, j]: close(p, t, P.C[t, j], "event")      # sold at the close before a rights/demerger ex-date
        if n == len(T) - 1:
            for p in list(pos): close(p, t, p["last"], "end")
            break
        sell, buy = set(), []                                  # 4. decisions at the close for tomorrow
        if mom:
            if n % 21 == 0:
                r = signal(P, name, t); sell = {p["j"] for p in pos if p["j"] not in r[:20]}; buy = r[:SLOTS + 3]
        else: sell = {p["j"] for p in pos if rule_exit(P, name, p, t)}; buy = signal(P, name, t)
        buy = [j for j in buy if j not in sell]
    return out


def stats(R):
    if not R: return dict(n=0, net=0.0, pf=0.0, dd=0.0)
    x = np.array([r["net"] for r in sorted(R, key=lambda r: r["t1"])]); eq = CAP + np.cumsum(x); pk = np.maximum.accumulate(np.r_[CAP, eq])[1:]
    return dict(n=len(x), net=x.sum(), pf=x[x > 0].sum() / max(1e-9, -x[x < 0].sum()), dd=((pk - eq) / pk).max() * 100, win=(x > 0).mean(), avgw=x[x > 0].mean() if (x > 0).any() else 0, avgl=x[x < 0].mean() if (x < 0).any() else 0,
                gross=sum(r["gross"] for r in R), costs=sum(r["costs"] for r in R), days=np.mean([r["days"] for r in R]), dd_mtm=np.nan)


def control(P, R, draws=1000, seed=5):
    """Random stock from the same day's universe, same entry day and holding length, same 6% stop; p = share of draws with net >= real."""
    rng = np.random.default_rng(seed); tab = []
    for r in R:
        c = np.where(P.U[r["t0"] - 1] & ~np.isnan(P.O[r["t0"]]) & ~np.isnan(P.C[r["t1"]]))[0]; t0, t1 = r["t0"], r["t1"]
        e = P.O[t0, c] / P.cf[t0, c] * (1 + SLIP); q = np.floor(np.minimum(SLOT / e, RISK / (e * STOP))); st = e * (1 - STOP)
        O, L = P.O[t0:t1 + 1, c] / P.cf[t0, c], P.L[t0:t1 + 1, c] / P.cf[t0, c]; hit = L <= st; k = np.where(hit.any(0), hit.argmax(0), -1); i = np.arange(len(c))
        px = np.where(k >= 0, np.minimum(st, np.where(k > 0, O[k, i], st)), P.C[t1, c] / P.cf[t0, c]) * (1 - SLIP)
        last = np.where(k >= 0, k, t1 - t0); dv = np.cumsum(np.vstack([np.zeros(len(c)), P.DV[t0 + 1:t1 + 1, c]]), axis=0)[last, i] / P.cf[t0, c]
        b, s_ = q * e, q * px; tab.append(np.array([s - x + d - cost(x, s) if qq >= 1 else 0.0 for x, s, d, qq in zip(b, s_, dv * q, q)])[rng.integers(0, len(c), draws)])
    tot = np.sum(tab, axis=0); real = sum(r["net"] for r in R); return float((tot >= real).mean()), float(tot.mean())


def line(lab, R, extra=""):
    s = stats(R)
    if s["n"]: print(f"  {lab:12s} n={s['n']:4d} gross={s['gross']:8.0f} costs={s['costs']:7.0f} net={s['net']:8.0f} PF={s['pf']:.2f} win={s['win']:.0%} avgW={s['avgw']:.0f} avgL={s['avgl']:.0f} DD={s['dd']:.1f}% hold={s['days']:.0f}d {extra}", flush=True)
    else: print(f"  {lab:12s} no trades")
    return s


def years(R):
    y = {}; [y.__setitem__(r["d1"][:4], y.get(r["d1"][:4], 0) + r["net"]) for r in R]; return {k: round(v) for k, v in sorted(y.items())}


if __name__ == "__main__":
    w = sys.argv[1]; lo, hi = WIN[w]; P = Panel(np.load(daily_panel.OUT)); T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]
    a, b = P.nifty[T[0]], P.nifty[T[-1]]; print(f"== {w} {P.D[T[0]]}..{P.D[T[-1]]} sessions={len(T)} | Nifty 50 {b / a - 1:+.1%}; the same Rs 25,000 in the index = Rs {25_000 * (b / a - 1):,.0f} before costs and dividends")
    for v in (VAR if w == "train" else sys.argv[2:]):
        R = run(P, v, lo, hi); s = stats(R); x2 = stats(run(P, v, lo, hi, mult=2.0)); p, avg = control(P, R) if R else (1, 0)
        ok = s["net"] > 0 and s["pf"] >= (1.2 if w == "confirm" else 1.3) and (w == "confirm" or x2["net"] > 0) and p <= (0.10 if w == "confirm" else 0.05) and (w != "test" or s["dd"] <= 8)
        line(v, R, f"2xcost={x2['net']:.0f} random={avg:.0f} p={p:.3f} {'PASS' if ok else 'fail'}"); print("      ", years(R), {k: sum(r["why"] == k for r in R) for k in {r["why"] for r in R}})
