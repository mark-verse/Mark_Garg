"""S16 (rules fixed in backtests/TRIALS.md): staggered momentum and ETF trend. python -m src.research.run_s16 design|unseen"""
import csv, glob, os, sys
import numpy as np
from src.research import run_s14 as R
WIN = {"design": ("data/raw/daily_panel.npz", "2017-01-01", "2026-12-18"), "unseen": ("data/raw/daily_panel_old.npz", "2011-01-01", "2015-12-31")}
SIG, STOPS, CYC = ("M126", "M252", "R126"), (0.06, 0.10), 21
OFF = 7          # sessions between the sleeves


def rank(P, sig, t, memo={}):
    if (id(P), sig, t) not in memo:
        m = P.mom[int(sig[1:])][t]
        if sig[0] == "R": m = m / np.nanstd(P.r1[max(0, t - 125):t + 1], axis=0)
        with np.errstate(invalid="ignore"): c = np.where(P.U[t] & (m > 0))[0]
        memo[(id(P), sig, t)] = [int(x) for x in c[np.argsort(-m[c], kind="stable")][:20]]
    return memo[(id(P), sig, t)]


def run(P, sig, stop, T, k, mult=1.0, lock=None, snap=None, flat=None):
    """T = day indexes, k = start day. Returns trades and the daily marked-to-market equity. lock = (no_sell, no_buy) day x stock masks: a blocked sale waits for the next open that can trade. snap = dict to receive the open positions and tomorrow's plan instead of closing at the end (paper trading). flat = days after whose close everything is sold and nothing is chosen (S17 only)."""
    ns, nb = lock if lock else (np.zeros_like(P.U), np.zeros_like(P.U))
    pos, plan, out, cash, eq = {}, {}, [], 0.0, []; ev = np.vstack([P.other[1:], getattr(P, "tomorrow", np.zeros(P.U.shape[1], bool))])     # ex-dates of the next session (announced in advance)

    def close(s, t, px, why):
        nonlocal cash
        p = pos.pop(s); b, x = p["q"] * p["e"], p["q"] * px * (1 - R.SLIP) / p["cf"]; c = R.cost(b, x, mult); net = x - b + p["div"] - c; cash += net
        out.append(dict(j=p["j"], sym=str(P.S[p["j"]]), t0=p["t0"], t1=t, d1=P.D[t], buy=b, gross=x - b + p["div"], costs=c, net=net, why=why, days=t - p["t0"] + 1, stuck=p["stuck"], px=px, slot=s, q=p["q"]))

    for n, t in enumerate(T):
        for s, p in list(pos.items()):
            j = p["j"]; p["div"] += p["q"] * P.DV[t, j] / p["cf"]
            if np.isnan(P.O[t, j]):
                p["miss"] += 1
                if p["miss"] >= 5: close(s, t, p["last"], "delisted")
            else:
                p["miss"] = 0
                if (s in plan or p["must"] or P.O[t, j] <= p["stop"]) and ns[t, j]: p["must"] = p["must"] or ("rule" if s in plan else "gap_stop"); p["stuck"] += 1
                elif s in plan: close(s, t, P.O[t, j], "rule")
                elif p["must"]: close(s, t, P.O[t, j], p["must"])
                elif P.O[t, j] <= p["stop"]: close(s, t, P.O[t, j], "gap_stop")
        for s, c in plan.items():
            for j in c:
                if s in pos: break
                if np.isnan(P.O[t, j]) or nb[t, j] or P.other[t, j] or any(p["j"] == j for p in pos.values()): continue
                e = P.O[t, j] / P.cf[t, j] * (1 + R.SLIP); q = int(min(R.SLOT // e, R.RISK // (e * stop)))
                if q >= 1: pos[s] = dict(j=j, t0=t, e=e, q=q, cf=P.cf[t, j], stop=e * (1 - stop) * P.cf[t, j], div=0.0, miss=0, last=P.O[t, j], must=None, stuck=0)
        plan = {}
        for s, p in list(pos.items()):
            j = p["j"]
            if np.isnan(P.C[t, j]): continue
            p["last"] = P.C[t, j]
            if p["must"]: continue
            if P.L[t, j] <= p["stop"] and ns[t, j]: p["must"] = "gap_stop"; p["stuck"] += 1
            elif P.L[t, j] <= p["stop"]: close(s, t, p["stop"], "stop")
            elif ev[t, j]: close(s, t, P.C[t, j], "event")
        if n == len(T) - 1 and snap is None: [close(s, t, pos[s]["last"], "end") for s in list(pos)]
        eq.append(R.CAP + cash + sum(p["q"] * (p["last"] / p["cf"] - p["e"]) + p["div"] for p in pos.values()))
        if flat is not None and flat[t]: plan = {s: [] for s in pos}; continue
        for s in range(R.SLOTS):
            if n >= k + OFF * s and (n - k - OFF * s) % CYC == 0:
                r = rank(P, sig, t)
                if s not in pos or pos[s]["j"] not in r: plan[s] = r[:R.SLOTS + 3]
    if snap is not None: snap.update(pos=pos, plan=plan)
    return out, np.array(eq)


def dd(eq, cap=R.CAP):
    pk = np.maximum.accumulate(np.r_[cap, eq])[1:]; return ((pk - eq) / pk).max() * 100


def etf(lo, hi):
    """Adjusted closes of the three ETFs; face-value splits (10:1 or 100:1) are read from the price step."""
    N = ("NIFTYBEES", "JUNIORBEES", "GOLDBEES"); D, X = [], []
    for f in sorted(glob.glob("data/raw/nse_pr/pd/*.txt")):
        d = os.path.basename(f)[:10]
        if d < lo or d > hi: continue
        q = {r[2].strip(): float(r[8]) for r in csv.reader(open(f, errors="replace")) if len(r) > 13 and r[2].strip() in N and r[1].strip() == "EQ"}
        D.append(d); X.append([q.get(n, np.nan) for n in N])
    X = np.array(X); F = np.ones(3)
    for i in range(1, len(X)):
        for a in range(3):
            if np.isnan(X[i, a]): X[i, a] = X[i - 1, a]; continue
            y = X[i, a] * F[a] / X[i - 1, a]
            for m in (10, 100):
                if abs(y * m - 1) < 0.15: F[a] *= m; print("   split", N[a], D[i], m)
            X[i, a] *= F[a]
    return D, X


def etf_run(D, X, rule, lo, k, mult=1.0):
    i0 = next(i for i, d in enumerate(D) if d >= lo) + k; hold = np.zeros(3); basis = np.zeros(3); cash = 50000.0; eq, want, tr = [], None, 0
    for i in range(i0, len(D)):
        if want is not None:
            for a in range(3):
                if (want[a] > 0) != (hold[a] > 0):
                    tr += 1
                    if hold[a] > 0: v = hold[a] * X[i, a] * (1 - R.SLIP); cash += v - R.cost(basis[a], v, mult); hold[a] = 0
                    else: basis[a] = want[a] * 25000; hold[a] = basis[a] / (X[i, a] * (1 + R.SLIP)); cash -= basis[a]
            want = None
        eq.append(cash + (hold * X[i]).sum())
        if (i - i0) % CYC == 0:
            if rule == "HOLD": want = [.5, 0, .5]
            elif rule == "TREND": want = [.5 * (X[i, a] > X[i - 199:i + 1, a].mean()) if a != 1 else 0 for a in range(3)]
            else: r = X[i] / X[i - 252] - 1; b = int(np.argmax(r)); want = [float(a == b and r[b] > 0) for a in range(3)]
    for a in range(3):
        if hold[a] > 0: v = hold[a] * X[-1, a] * (1 - R.SLIP); cash += v - R.cost(basis[a], v, mult)
    return cash - 50000, dd(np.array(eq), 50000.0), tr


if __name__ == "__main__":
    w = sys.argv[1]; f, lo, hi = WIN[w]; P = R.Panel(np.load(f)); T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]; nf = P.nifty[T]; nf = nf[~np.isnan(nf)]
    print(f"== {w} {P.D[T[0]]}..{P.D[T[-1]]} sessions {len(T)} | Nifty {nf[-1] / nf[0] - 1:+.1%} -> Rs 25,000 = {25000 * (nf[-1] / nf[0] - 1):,.0f}, daily drawdown on Rs 50,000 {dd(50000 + 25000 * (nf / nf[0] - 1)):.1f}%")
    for sig in SIG:
        for st in STOPS:
            R.STOP = st; Q = [run(P, sig, st, T, k) for k in range(CYC)]; S = [R.stats(q[0]) for q in Q]; net = [s["net"] for s in S]; D = [dd(q[1]) for q in Q]
            x2 = np.mean([sum(r["net"] for r in run(P, sig, st, T, k, 2.0)[0]) for k in range(CYC)]); rnd = [R.control(P, q[0], 200)[1] for q in Q]; Y = {}
            for q in Q:
                for y, a in R.years(q[0]).items(): Y[y] = Y.get(y, 0) + a / CYC
            print(f"  {sig}_{int(st * 100):02d}  mean {np.mean(net):7.0f} worst {min(net):7.0f} best {max(net):7.0f} | up {sum(x > 0 for x in net)}/21 | PF {np.mean([s['pf'] for s in S]):.2f} win {np.mean([s['win'] for s in S]):.0%} trades {np.mean([s['n'] for s in S]):.0f} | 2xcost {x2:7.0f} | random {np.mean(rnd):7.0f} beats {sum(a > b for a, b in zip(net, rnd))}/21 | dailyDD {np.mean(D):.1f}% worst {max(D):.1f}% | net/DD {np.mean(net) / np.mean(D):.0f} | {({y: round(a) for y, a in sorted(Y.items())})}", flush=True)
    D, X = etf(f"{int(lo[:4]) - 1}-01-01", hi)
    for rule in ("TREND", "DUAL", "HOLD"):
        Z = [etf_run(D, X, rule, lo, k) for k in range(CYC)]; x2 = np.mean([etf_run(D, X, rule, lo, k, 2.0)[0] for k in range(CYC)]); a = [z[0] for z in Z]
        print(f"  ETF {rule:5s} mean {np.mean(a):7.0f} worst {min(a):7.0f} best {max(a):7.0f} | up {sum(x > 0 for x in a)}/21 | 2xcost {x2:7.0f} | orders {np.mean([z[2] for z in Z]):.0f} | dailyDD {np.mean([z[1] for z in Z]):.1f}% worst {max(z[1] for z in Z):.1f}% | net/DD {np.mean(a) / np.mean([z[1] for z in Z]):.0f}")
