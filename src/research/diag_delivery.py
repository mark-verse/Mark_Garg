"""Diagnosis of the multi-day delivery trades (S14, S16). A stopped trade is replayed on real prices with the same planned exit but no stop."""
import pickle, sys
import numpy as np
from src.research import run_s14 as R, run_s16 as W
from src.research.diag_common import *


def costs(b, x):
    br = sum(max(5.0, min(20.0, .001 * v)) for v in (b, x)); t = b + x; e = .000030699 * t; s = t * 10 / 1e7
    return dict(brokerage=br, stt=.001 * t, exchange=e, sebi=s, stamp=.00015 * b, gst=.18 * (br + e + s + 20), dp=20.0)


def held(P, r, end, leave):
    """Exit of the same position if there were no stop. leave(t) = True when the strategy's own rule says sell at tomorrow's open."""
    j, t = r["j"], r["t1"]; last = P.C[t, j]; miss = 0
    while True:
        if t >= end: return t, last, False
        if t > r["t1"] and t + 1 < len(P.D) and P.other[t + 1, j] and not np.isnan(P.C[t, j]): return t, P.C[t, j], False
        go = leave(t); t += 1
        if np.isnan(P.O[t, j]):
            miss += 1
            if miss >= 5: return t, last, False
            continue
        miss = 0
        if go: return t, P.O[t, j], True
        last = P.C[t, j]


def split(P, r, end, leave):
    j, t0, t1, b = r["j"], r["t0"], r["t1"], r["buy"]; cf = P.cf[t0, j]; e = P.O[t0, j] / cf * (1 + R.SLIP); q = round(b / e); div = q * P.DV[t0 + 1:t1 + 1, j].sum() / cf; x = r["gross"] - div + b
    c = costs(b, x); assert abs(sum(c.values()) - r["costs"]) < .01; st = r["why"] in ("stop", "gap_stop"); slip = b - b / (1 + R.SLIP) + x / (1 - R.SLIP) - x
    o = dict(gross0=r["gross"] + slip, slip=slip, parts=c, net=r["net"], notional=b, stopped=st, date=r["d1"], sym=r["sym"], side=1, d0=P.D[t0])
    if st:
        t, px, open_exit = held(P, r, end, leave); v = q * px * (1 - R.SLIP) / cf; dv = q * P.DV[t0 + 1:t + 1, j].sum() / cf; hi = P.H[t1 + 1:t + (0 if open_exit else 1), j]
        o.update(cf_net=v - b + dv - R.cost(b, v), back=bool(len(hi) and np.nanmax(np.r_[hi, -1]) >= P.O[t0, j]), hit=None)
    return o


def s14(P, v, lo, hi, k=0):
    T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]; n0 = T[0]
    def leave(r):
        if v.startswith("MOM"): return lambda t: (t - n0) % 21 == 0 and r["j"] not in R.signal(P, v, t)[:20]
        return lambda t: R.rule_exit(P, v, r, t)
    return [split(P, r, T[-1], leave(r)) for r in R.run(P, v, lo, hi)]


def s16(P, sig, stop, T, k):
    out, _ = W.run(P, sig, stop, T, k)
    return [split(P, r, T[-1], lambda t, r=r: (t - (r["t0"] - 1)) % W.CYC == 0 and r["j"] not in W.rank(P, sig, t)) for r in out]


if __name__ == "__main__":
    P = R.Panel(np.load("data/raw/daily_panel.npz")); M = {}
    for v in R.VAR: M[f"{v} 2017-21"] = s14(P, v, *R.WIN["train"])
    for v in ("MOM126_F0", "MOM252_F0", "MOM252_F1"): M[f"{v} 2022-24"] = s14(P, v, *R.WIN["confirm"])
    M["MOM126_F0 2025-26"] = s14(P, "MOM126_F0", *R.WIN["test"]); print("S14: registered schedule"); report([block(k, T) for k, T in M.items()]); sys.stdout.flush()
    pickle.dump(M, open(sys.argv[1], "wb"))
    print("\nS16: all 21 start days pooled, then divided by 21 for the rupee columns below (overlapping, so not 21 independent samples)")
    for w, (f, lo, hi) in W.WIN.items():
        Q = P if w == "design" else R.Panel(np.load(f)); T = [t for t in range(len(Q.D)) if lo <= Q.D[t] <= hi]; O = []
        for sig in W.SIG:
            for st in W.STOPS:
                R.STOP = st; X = [t for k in range(W.CYC) for t in s16(Q, sig, st, T, k)]; o = block(f"{sig} stop {st:.0%} {lo[:4]}-{hi[:4]}", X)
                for key in ("gross", "slip", "charges", "net", "actual", "held"): o[key] /= W.CYC
                o["cf_se"] /= W.CYC; o["parts"] = {p: c / W.CYC for p, c in o["parts"].items()}; o["t_gross"] = np.mean([block("", [t for t in s16(Q, sig, st, T, k)])["t_gross"] for k in (0, 7, 14)]); O.append(o)
        report(O); sys.stdout.flush()
