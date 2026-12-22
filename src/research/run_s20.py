"""S20: buy a 3 or 4 day fall in a stock above its 200-day average, sell on the bounce or after 10 sessions. Rules and pass rule in backtests/TRIALS.md (S20), written before any run.
  python -m src.research.run_s20 check     # this engine must reproduce the earlier S14 dip result trade for trade
  python -m src.research.run_s20 split     # every stock ever in the daily top 100, cut into two random halves with a fixed seed; two separate files
  python -m src.research.run_s20 build     # all 8 versions on half A, 2011-2026
  python -m src.research.run_s20 open      # ONE run of the frozen version on half B, 2011-2026"""
import hashlib, itertools, json, os, subprocess, sys
import numpy as np
from types import SimpleNamespace
from src.research import paper_m126 as F, run_s14 as R, watch
FULL, HALF, SEED = "data/raw/daily_panel_full.npz", {h: f"data/raw/s20_half_{h}.npz" for h in "AB"}, 20261223
START, END, HOLD, MIN_TRADES = "2011-01-01", "2026-12-18", 10, 100
SPLIT, FROZEN, OPENED = "strategies/S20_SPLIT.json", "strategies/S20_FROZEN.json", "backtests/results/s20_locked_test.txt"
GRID = {f"D{n}_F{int(f * 100)}_{x}": (n, f, x) for n, f, x in itertools.product((3, 4), (0.0, .05), ("up", "ma5"))}      # straight down days, smallest total fall, what counts as the bounce


def dips(P, n, f):
    """day x stock: total fall over the last n sessions where all n closed lower, none of them a demerger or rights ex-date, the stock is above its 200-day average and allowed; NaN elsewhere."""
    with np.errstate(all="ignore"):
        d = (P.r1 < 0) & ~P.other; a = d.copy()        # a demerger or rights ex-date is a bookkeeping drop, not a fall
        for i in range(1, n): a[i:] &= d[:-i]
        a[:n] = False; fall = np.full_like(P.C, np.nan); fall[n:] = P.C[n:] / P.C[:-n] - 1
        return np.where(a & P.U & (P.C > P.ma200) & (fall <= -f), fall, np.nan)


def bounce(P, x):
    with np.errstate(all="ignore"): return P.r1 > 0 if x == "up" else P.C > P.ma5


def run(P, K, B, lo, hi, lock=None, mult=1.0, slip=R.SLIP):
    """K = rank key per day and stock (smallest first, NaN = no signal), B = bounce mask. Decide at the close, trade at the next open. A sale blocked at the lower circuit waits for the next open that can trade."""
    ns, nb = lock if lock else (np.zeros_like(P.U), np.zeros_like(P.U)); T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]; pos, out, sell, buy, real, eq = [], [], set(), [], 0.0, []

    def close(p, t, px, why):
        nonlocal real
        b, s = p["q"] * p["e"], p["q"] * px * (1 - slip) / p["cf"]; c = R.cost(b, s, mult); slp = p["q"] * p["e"] * slip / (1 + slip) + p["q"] * px * slip / p["cf"]; net = s - b + p["div"] - c; real += net; pos.remove(p)
        out.append(dict(j=p["j"], sym=str(P.S[p["j"]]), t0=p["t0"], t1=t, d0=P.D[p["t0"]], d1=P.D[t], buy=b, gross=s - b + p["div"], raw=s - b + p["div"] + slp, slip=slp, costs=c, net=net, why=why, days=t - p["t0"] + 1))

    for n, t in enumerate(T):
        for p in list(pos):
            j = p["j"]; p["div"] += p["q"] * P.DV[t, j] / p["cf"]
            if np.isnan(P.O[t, j]):
                p["miss"] += 1
                if p["miss"] >= 5: close(p, t, p["last"], "delisted")
                continue
            p["miss"] = 0; why = p["must"] or ("rule" if j in sell else "gap_stop" if P.O[t, j] <= p["stop"] else None)
            if why and ns[t, j]: p["must"] = why
            elif why: close(p, t, P.O[t, j], why)
        for j in buy:
            if len(pos) >= R.SLOTS: break
            if np.isnan(P.O[t, j]) or nb[t, j] or P.other[t, j] or any(p["j"] == j for p in pos): continue
            e = P.O[t, j] / P.cf[t, j] * (1 + slip); q = int(min(R.SLOT // e, R.RISK // (e * R.STOP)))
            if q >= 1: pos.append(dict(j=j, t0=t, e=e, q=q, cf=P.cf[t, j], stop=e * (1 - R.STOP) * P.cf[t, j], div=0.0, miss=0, last=P.C[t, j], must=None))
        for p in list(pos):
            j = p["j"]
            if np.isnan(P.C[t, j]): continue
            p["last"] = P.C[t, j]
            if p["must"]: continue
            if P.L[t, j] <= p["stop"]:
                if ns[t, j]: p["must"] = "gap_stop"
                else: close(p, t, p["stop"], "stop")
            elif t + 1 < len(P.D) and P.other[t + 1, j]: close(p, t, P.C[t, j], "event")
        if n == len(T) - 1: [close(p, t, p["last"], "end") for p in list(pos)]
        eq.append(R.CAP + real + sum(p["q"] * (p["last"] / p["cf"] - p["e"]) + p["div"] for p in pos))
        sell = {p["j"] for p in pos if B[t, p["j"]] or t - p["t0"] + 1 >= HOLD}; c = np.where(~np.isnan(K[t]))[0]; buy = [int(j) for j in c[np.argsort(K[t, c], kind="stable")] if j not in sell]
    return out, np.array(eq)


def measure(X, eq):
    s = R.stats(X); pk = np.maximum.accumulate(np.r_[R.CAP, eq])[1:]; raw, c = sum(r["raw"] for r in X), sum(r["costs"] + r["slip"] for r in X); no = sum(r["buy"] for r in X)
    return dict(n=len(X), net=s["net"], times=raw / c if c else 0, ok=s["net"] > 0 and raw >= 2 * c, text=f"n={len(X):4d} before any cost {raw:7.0f} (Rs {raw / len(X):5.1f}, {raw / no * 1e2:5.2f}% a trade) all costs {c:7.0f} (Rs {c / len(X):5.1f}, {c / no * 1e2:4.2f}%) = {raw / c:5.2f}x | NET {s['net']:8.0f} PF {s['pf']:.2f} win {s['win']:.0%} hold {s['days']:.1f}d daily drop {((pk - eq) / pk).max() * 100:5.1f}%") if X else dict(n=0, net=0, times=0, ok=False, text="no trades")


def allowed(z):
    """The S14 universe (top 100 by traded value that day) without computing the rest of the panel."""
    C = z["c"]; liq = np.where((C >= 20) & (C <= 8000) & z["eq"] & (np.cumsum(~np.isnan(C), axis=0) >= 252) & ~np.isnan(C), z["med"], 0); U = np.zeros_like(z["eq"]); np.put_along_axis(U, np.argsort(-liq, axis=1)[:, :100], True, axis=1); return U & (liq > 0)


def halves(names): p = np.random.default_rng(SEED).permutation(sorted(names)); return sorted(map(str, p[: len(p) // 2])), sorted(map(str, p[len(p) // 2:]))


def split():
    z = dict(np.load(FULL)); D, S = [str(d) for d in z["dates"]], z["syms"]; U = allowed(z); on = np.array([d >= START for d in D]); names = [str(x) for x in S[U[on].any(0)]]; U &= ~watch.blocked(SimpleNamespace(U=U, S=S, D=D)); info = dict(seed=SEED, stocks=len(names), period=[START, D[-1]])
    for h, L in zip("AB", halves(names)):
        k = np.where(np.isin(S, L))[0]; np.savez(HALF[h], U=U[:, k], **{n: v if v.ndim == 1 and n != "syms" else v[k] if n == "syms" else v[:, k] for n, v in z.items()})
        info[f"half_{h}"] = L; info[f"half_{h}_sha256_close"] = hashlib.sha256(z["c"][:, k].tobytes()).hexdigest(); info[f"half_{h}_allowed_per_day"] = round(float(U[on][:, k].sum(1).mean()), 1)
    json.dump(info, open(SPLIT, "w"), indent=1); print({k: v if not isinstance(v, list) or len(v) < 5 else f"{len(v)} stocks: {', '.join(v[:6])}..." for k, v in info.items()})


def load(h):
    z = np.load(HALF[h]); P = R.Panel(z); P.U = z["U"]; return P, F.locks(P)


def every(P, K, lo, hi, H=(1, 3, 5, 10)):
    """Report only: average move after EVERY signal, next open to the close h sessions later, minus the same for all allowed stocks above their 200-day average that day."""
    T = [t for t in range(len(P.D) - 11) if lo <= P.D[t] <= hi]; o = []
    for h in H:
        a, b = [], []
        for t in T:
            with np.errstate(all="ignore"): r = np.where(P.other[t + 1:t + h + 1].any(0), np.nan, P.C[t + h] / P.O[t + 1] - 1); g = P.U[t] & (P.C[t] > P.ma200[t]) & ~np.isnan(r)
            k = g & ~np.isnan(K[t])
            if k.any(): a.append(r[k].mean()); b.append(r[g].mean())
        a, b = np.array(a), np.array(b); x = a - b; o.append(f"{h}d {a.mean():+.2%} (vs all uptrend stocks {x.mean():+.2%}, t {x.mean() / x.std(ddof=1) * len(x) ** .5 / max(1, h) ** .5:.1f})")
    return f"signal days {len(a)}: " + " | ".join(o)


def detail(P, K, B, L, lo, hi):
    X, e = run(P, K, B, lo, hi, L); y = R.years(X); per = lambda a, b: round(sum(v for k, v in y.items() if a <= int(k) <= b)); w = sorted(r["net"] for r in X)
    print("  by year:", y); print(f"  2011-16 {per(2011, 2016)} | 2017-21 (a near copy was already tested here) {per(2017, 2021)} | 2022-26 {per(2022, 2099)}"); print("  exits:", {k: sum(r['why'] == k for r in X) for k in sorted({r['why'] for r in X})}, "| worst trade", round(w[0]), "| without 5 best", round(sum(w[:-5])))
    p, avg = R.control(P, X, 300); print(f"  random allowed stocks, same days: {avg:.0f} (p {p:.3f})"); print("  every signal:", every(P, K, lo, hi))


def build():
    P, L = load("A"); assert set(P.S) == set(json.load(open(SPLIT))["half_A"]); hi = P.D[-1]; T = [t for t in range(len(P.D)) if P.D[t] >= START]; nf = P.nifty[T]; nf = nf[~np.isnan(nf)]; print(f"half A, {len(P.S)} stocks, {P.D[T[0]]}..{hi}, {len(T)} sessions; Nifty price only on Rs 25,000: {25000 * (nf[-1] / nf[0] - 1):.0f}"); M = {}
    for n, (a, f, x) in GRID.items(): X, e = run(P, dips(P, a, f), bounce(P, x), START, hi, L); M[n] = measure(X, e); print(f"{n:11s} {M[n]['text']}", flush=True)
    ok = [n for n in GRID if M[n]["ok"] and M[n]["n"] >= MIN_TRADES]; best = max(ok or GRID, key=lambda n: M[n]["net"]); a, f, x = GRID[best]
    print(f"\nMAY OPEN THE BOX: {ok or 'NONE: DROPPED, box stays closed'}\n{'CHOSEN' if ok else 'least bad by net, for information only'} {best}"); detail(P, dips(P, a, f), bounce(P, x), L, START, hi)
    for n in ("D3_F0_up", "D3_F5_up", "D4_F0_up", "D4_F5_up"): print(f"  every signal {n[:5]}:", every(P, dips(P, *GRID[n][:2]), START, hi))
    if ok: json.dump(dict(version=best), open(FROZEN, "w"), indent=1)


def open_box():
    if os.path.exists(OPENED): sys.exit("The box has been opened once. It stays closed.")
    if subprocess.run(["git", "ls-files", "--error-unmatch", FROZEN], capture_output=True).returncode or subprocess.run(["git", "diff", "--quiet", "HEAD", "--", FROZEN, "src/research/run_s20.py"]).returncode: sys.exit("Commit the frozen version first.")
    v = json.load(open(FROZEN))["version"]; a, f, x = GRID[v]; P, L = load("B"); K, B = dips(P, a, f), bounce(P, x); X, e = run(P, K, B, START, END, L); m = measure(X, e); t = f"LOCKED HALF B, {len(P.S)} stocks, {START}..{END}, {v}\n{m['text']}\n{'PASS' if m['ok'] else 'FAIL: DROPPED'}"
    open(OPENED, "w").write(t + "\n"); print(t); detail(P, K, B, L, START, END)


def check():
    """S14's REV_F0 on 2017-2021 through this engine (no lists, no circuit rule), against S14's own engine."""
    P = R.Panel(np.load("data/raw/daily_panel.npz")); assert (allowed(np.load("data/raw/daily_panel.npz")) == P.U).all(); K = np.where(P.U & (P.rsi2 < 10) & (P.C > P.ma200), P.rsi2, np.nan); lo, hi = R.WIN["train"]; a, _ = run(P, K, bounce(P, "ma5"), lo, hi); b = R.run(P, "REV_F0", lo, hi)
    f = lambda X: sorted((r["sym"], r["d0"], r["d1"], round(r["net"], 4)) for r in X); print("this engine", len(a), round(sum(r["net"] for r in a)), "| S14 engine", len(b), round(sum(r["net"] for r in b)), "| identical:", f(a) == f(b))


if __name__ == "__main__": dict(check=check, split=split, build=build, open=open_box)[sys.argv[1]]()
