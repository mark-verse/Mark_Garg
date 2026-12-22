"""S21: weekly NIFTY option spreads whose worst loss is fixed before entry, Feb 2019 to Dec 2026. Rules and pass rule in backtests/TRIALS.md (S21), written before any run.
  python -m src.research.run_s21 check     # must reproduce the old 88% spread of 2026 (49 trades, -16,569)
  python -m src.research.run_s21 run       # all 12 versions, the ugly weeks one by one
Rupees are for ONE lot at today's size: every old price is multiplied by (Nifty now / Nifty at entry), lot 65, today's charges."""
import csv, itertools, os, sys, yaml
from collections import Counter, defaultdict
import numpy as np
from src.core.costs import charges
DIR, LOT, START, SEEN = "data/raw/opt_nifty", 65, "2019-02-11", "2024-11-21"
RATES = {**yaml.safe_load(open("config/costs.yaml")), "exch_options_pct": 0.03553}
GRID = {f"{s}_{int(d * 1000):02d}_{int(w * 1000)}": (s, d, w) for s, d, w in itertools.product(("put", "condor"), (.01, .015, .02), (.004, .008))}      # put spread only, or put + call spread; short strike distance; wing width
UGLY = (("2020-02-20", "2020-04-10", "crash of March 2020"), ("2022-02-15", "2022-03-10", "Ukraine, February 2022"), ("2024-05-28", "2024-06-14", "election result, June 2024"), ("2024-07-30", "2024-08-10", "August 2024 fall"), ("2025-04-01", "2025-04-12", "tariff fall, April 2025"))


def load():
    z = np.load("data/raw/daily_panel_full.npz"); spot = {str(d): float(x) for d, x in zip(z["dates"], z["nifty"]) if not np.isnan(x)}; ch = {}
    for f in sorted(os.listdir(DIR)):
        d = f[:10]; c = defaultdict(dict)
        for e, k, t, px, n, oi in csv.reader(open(f"{DIR}/{f}")): c[(e, t)][float(k)] = (float(px), int(n))
        ch[d] = c
    return spot, ch


def pick(c, spot, d, w, side):
    """(short strike, long strike, their closes). Short = the first listed strike at least d away from spot; wing = width rounded to a multiple of 50. Both must have traded that day; otherwise the next strike further out, at most 3 tries."""
    W = max(50, 50 * round(w * spot / 50)); K = sorted((k for k in c if (k <= spot * (1 - d) if side == "PE" else k >= spot * (1 + d)) and k % 50 == 0), reverse=side == "PE")
    for k in K[:3]:
        l = k - W if side == "PE" else k + W
        if l in c and c[k][1] > 0 and c[l][1] > 0 and c[k][0] > 0 and c[l][0] > 0: return k, l, c[k][0], c[l][0]
    return None


def run(spot, ch, v, slip=.05, floor=.10, mult=1.0, lo=START, hi="9999", scale=True, rates=RATES, choose=pick):
    s, d, w = v; days = [x for x in sorted(ch) if x in spot]; exp = sorted({e for x in days for e, t in ch[x] if e == x}); now = spot[days[-1]]; out, skip = [], Counter()
    for i in range(1, len(days)):
        day = days[i]
        if days[i - 1] not in exp or not lo <= day <= hi: continue
        e = next((x for x in exp if x > day), None)
        if e is None: skip["not expired yet"] += 1; continue
        f = now / spot[day] if scale else 1.0; legs, credit, fee, W, slp = [], 0.0, 0.0, 0.0, 0.0
        for side in ("PE", "CE")[: 1 if s == "put" else 2]:
            x = choose(ch[day].get((e, side), {}), spot[day], d, w, side)
            if x is None: legs = None; break
            k, l, a, b = x; sa, sb = max(floor, slip * a), max(floor, slip * b); credit += (a - sa) - (b + sb); slp += sa + sb; W = max(W, abs(k - l)); legs.append((side, k, l))
            fee += charges("sell", "option", max(0, a - sa) * f, LOT, rates)["total"] + charges("buy", "option", (b + sb) * f, LOT, rates)["total"]
        if not legs: skip["strikes not traded"] += 1; continue
        if credit <= 0: skip["no credit"] += 1; continue
        S = spot[e]; iv = lambda side, k: max(k - S, 0.0) if side == "PE" else max(S - k, 0.0); owe = sum(iv(a, k) - iv(a, l) for a, k, l in legs); stt = sum(iv(a, l) for a, k, l in legs) * f * LOT * rates["stt_options_sell_pct"] / 100
        q = f * LOT; cost = (fee + stt) * mult; net = (credit - owe) * q - cost
        out.append(dict(entry=day, exp=e, spot=spot[day], end=S, move=S / spot[day] - 1, legs=legs, credit=credit * q, cap=(W - credit) * q + fee * mult, raw=(credit + slp - owe) * q, cost=cost + slp * q, stt=stt, net=net, days=len([x for x in days if day < x <= e])))
    return out, skip


def summ(T):
    if not T: return "no trades"
    n = np.array([t["net"] for t in T]); eq = np.cumsum(n); dd = (np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max(); W, L = n[n > 0], n[n <= 0]
    return f"n={len(n):3d} win {np.mean(n > 0):4.0%} avg win {W.mean() if len(W) else 0:5.0f} avg loss {L.mean() if len(L) else 0:6.0f} | before cost {np.mean([t['raw'] for t in T]):5.0f} cost {np.mean([t['cost'] for t in T]):4.0f} a trade | NET {n.sum():8.0f} (t {n.mean() / n.std(ddof=1) * len(n) ** .5:5.2f}) worst {n.min():6.0f} biggest cap {max(t['cap'] for t in T):5.0f} deepest fall {dd:6.0f}"


def verdict(spot, ch, v):
    T, sk = run(spot, ch, v); a, b = [t for t in T if t["exp"] < SEEN], [t for t in T if t["entry"] >= SEEN]; x2, _ = run(spot, ch, v, slip=.10, floor=.20); s = lambda X: sum(t["net"] for t in X)
    g = dict(all_years=s(T) > 0, unseen_2019_24=s(a) > 0, seen_2024_26=s(b) > 0, double_slippage=s(x2) > 0, cap_held=all(-t["net"] <= t["cap"] + t["stt"] + 1 for t in T)); return T, sk, a, b, x2, g


def main():
    spot, ch = load(); D = [d for d in sorted(ch) if d in spot]; print(f"{len(D)} sessions {D[0]}..{D[-1]}, option files without a Nifty close: {[d for d in ch if d not in spot]}, Nifty now {spot[D[-1]]}"); R = {}
    for n, v in GRID.items():
        R[n] = T, sk, a, b, x2, g = verdict(spot, ch, v); s = lambda X: round(sum(t["net"] for t in X)); print(f"{n:13s} {summ(T)}\n{'':13s} 2019-Nov 2024 (never seen) {s(a)} | since {s(b)} | slippage doubled {s(x2)} | skipped {dict(sk)} | {'PASS' if all(g.values()) else 'fail: ' + ', '.join(k for k, o in g.items() if not o)}", flush=True)
    ok = [n for n in GRID if all(R[n][5].values())]; best = max(ok or GRID, key=lambda n: sum(t["net"] for t in R[n][0])); print(f"\nPASS: {ok or 'NONE: DROPPED'} | {'chosen for paper' if ok else 'least bad, for information'}: {best}")
    for n in dict.fromkeys((best, "put_20_4", "condor_20_4")):
        T = R[n][0]; y = defaultdict(float); [y.__setitem__(t["exp"][:4], y[t["exp"][:4]] + t["net"]) for t in T]; print(f"\n{n} by year:", {k: round(x) for k, x in sorted(y.items())}, "| full or near-full losses (over 80% of cap):", sum(-t["net"] > .8 * t["cap"] for t in T), "of", len(T), "| average credit", round(np.mean([t["credit"] for t in T])), "average cap", round(np.mean([t["cap"] for t in T])))
        need = np.mean([t["cap"] for t in T]) / np.mean([t["cap"] + t["credit"] for t in T]); print(f"  needs to win about {need:.0%} of weeks to break even")
        for lo, hi, lab in UGLY:
            X = [t for t in T if t["exp"] >= lo and t["entry"] <= hi]; print(f"  {lab}: " + "; ".join(f"{t['entry']}>{t['exp']} Nifty {t['move']:+.1%} {t['net']:+.0f} (cap {t['cap']:.0f})" for t in X) + f" | total {sum(t['net'] for t in X):+.0f}")


def check():
    spot, ch = load(); r = yaml.safe_load(open("config/costs.yaml"))
    def old(c, s, d, w, side): K = [k for k in c if k <= s * .98 and c[k][0] > 0]; k = max(K); return (k, k - 100, c[k][0], c[k - 100][0]) if k - 100 in c and c[k - 100][0] > 0 else None
    T, sk = run(spot, ch, ("put", .02, 0), floor=0, lo="2026-01-01", scale=False, rates=r, choose=old); T = [t for t in T if t["exp"] <= "2026-12-18"]; print("old spread, 2026:", len(T), "trades", round(sum(t["net"] for t in T)), f"win {np.mean([t['net'] > 0 for t in T]):.0%}", dict(sk))


if __name__ == "__main__": dict(check=check, run=main)[sys.argv[1]]()
