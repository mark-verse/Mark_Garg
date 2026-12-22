"""STRESS TEST of the momentum candidate (3 stocks, 126-day momentum, 10% stop, monthly, staggered weeks). One change at a time; nothing is selected. Daily marked-to-market, all costs."""
import sys
from multiprocessing import Pool
import numpy as np
from src.research import run_s14 as R, run_s16 as W
SPAN = {"last5": ("data/raw/daily_panel.npz", "2022-01-01", "2026-12-18"), "2017-21": ("data/raw/daily_panel.npz", "2017-01-01", "2021-12-31"), "2011-15": ("data/raw/daily_panel_old.npz", "2011-01-01", "2015-12-31")}
BASE = dict(slots=3, slot=25000 / 3, stop=.10, look=126, skip=5, keep=20, off=7, slip=.001, mult=1.0)
SHAKE = {"BASE: 3 stocks, 10% stop": {}, "top 5, same total money (Rs 3,000 each)": dict(slots=5, slot=3000, off=4), "top 5, Rs 5,000 each": dict(slots=5, slot=5000, off=4), "top 2": dict(slots=2, slot=7500, off=10), "all bought on one day (no staggering)": dict(off=0),
         "stop 6%": dict(stop=.06), "stop 8%": dict(stop=.08), "stop 12%": dict(stop=.12), "stop 15%": dict(stop=.15), "lookback 105 days": dict(look=105), "lookback 147 days": dict(look=147), "lookback 189 days": dict(look=189),
         "skip last 0 days": dict(skip=0), "skip last 10 days": dict(skip=10), "keep while in top 10": dict(keep=10), "keep while in top 30": dict(keep=30), "slippage doubled": dict(slip=.002), "all charges doubled": dict(mult=2.0)}
P = T = None


def rank_with(look, skip, keep):
    m = {}
    def f(P, sig, t):
        if t not in m:
            with np.errstate(all="ignore"): x = P.C[t - skip] / P.C[t - look] - 1; c = np.where(P.U[t] & (x > 0))[0]
            m[t] = [int(i) for i in c[np.argsort(-x[c], kind="stable")][:keep]]
        return m[t]
    return f


def job(name):
    c = {**BASE, **SHAKE[name]}; R.SLOTS, R.SLOT, R.STOP, R.SLIP, W.OFF = c["slots"], c["slot"], c["stop"], c["slip"], c["off"]; W.rank = rank_with(c["look"], c["skip"], c["keep"]); out = []
    for k in range(21):
        r, eq = W.run(P, "M126", c["stop"], T, k, c["mult"]); inv = np.zeros(len(T))
        for q in r: inv[q["t0"] - T[0]:q["t1"] - T[0]] += q["buy"]
        pk = np.maximum.accumulate(np.r_[R.CAP, eq])[1:]; i = int((pk - eq).argmax()); a = int(np.argmax(np.r_[R.CAP, eq][:i + 1])); yr = {}; last = R.CAP
        for y in sorted({P.D[t][:4] for t in T}): e = eq[max(n for n, t in enumerate(T) if P.D[t][:4] == y)]; yr[y] = e - last; last = e
        net = sorted((q["net"] for q in r), reverse=True); out.append(dict(net=eq[-1] - R.CAP, dd=(pk - eq)[i], ddp=((pk - eq) / pk).max() * 100, frm=P.D[T[max(a - 1, 0)]], to=P.D[T[i]], low=eq.min(), yr=yr, n=len(r), x3=sum(net[3:]), x5=sum(net[5:]), inv=inv.mean(), rnd=R.control(P, r, 200, seed=k)[1] if name.startswith("BASE") else np.nan, best=max(r, key=lambda q: q["net"])["sym"]))
    return name, out


if __name__ == "__main__":
    w = sys.argv[1]; f, lo, hi = SPAN[w]; P = R.Panel(np.load(f)); T = [t for t in range(len(P.D)) if lo <= P.D[t] <= hi]; names = list(SHAKE)
    with Pool(4) as p: res = dict(p.imap(job, names))
    B = res[names[0]]; ys = list(B[0]["yr"]); avg = lambda o, k: np.mean([x[k] for x in o]); nf = P.nifty; print(f"=== {w}: {lo}..{hi}, start Rs 50,000, 21 possible start days")
    print("year   average     worst      best   start days up | Nifty the same year   Nifty on Rs 15,000"); p0 = nf[T[0] - 1]
    for y in ys:
        v = [x["yr"][y] for x in B]; e = nf[[t for t in T if P.D[t][:4] == y][-1]]; print(f"{y}  {np.mean(v):8.0f}  {min(v):8.0f}  {max(v):8.0f}   {sum(a > 0 for a in v):2d}/21         | {e / p0 - 1:+7.1%}   {15000 * (e / p0 - 1):8.0f}"); p0 = e
    print(f"total  {avg(B, 'net'):8.0f}  {min(x['net'] for x in B):8.0f}  {max(x['net'] for x in B):8.0f}   {sum(x['net'] > 0 for x in B)}/21 | Nifty {nf[T[-1]] / nf[T[0] - 1] - 1:+.1%} = {15000 * (nf[T[-1]] / nf[T[0] - 1] - 1):.0f} on Rs 15,000 | average money invested {avg(B, 'inv'):.0f} | random stocks {avg(B, 'rnd'):.0f}, beaten in {sum(x['net'] > x['rnd'] for x in B)}/21")
    n = nf[T]; e = 15000 * n / n[0]; print(f"Nifty on Rs 15,000: worst peak-to-bottom drop Rs {(np.maximum.accumulate(e) - e).max():.0f}")
    print("without each start day's best year:", round(np.mean([x["net"] - max(x["yr"].values()) for x in B])), "| profitable then:", sum(x["net"] - max(x["yr"].values()) > 0 for x in B), "/21 | without best 3 trades:", round(avg(B, "x3")), "| without best 5:", round(avg(B, "x5")), "| best year was", {y: sum(max(x["yr"], key=x["yr"].get) == y for x in B) for y in ys})
    d = max(B, key=lambda x: x["dd"]); print(f"max drawdown Rs: average {avg(B, 'dd'):.0f} ({avg(B, 'ddp'):.1f}%), worst {d['dd']:.0f} ({d['ddp']:.1f}%) from {d['frm']} to {d['to']}; lowest account value {min(x['low'] for x in B):.0f}, average low {avg(B, 'low'):.0f}")
    print("start day by start day (day: net / drawdown Rs):", " ".join(f"{k}:{x['net']:.0f}/{x['dd']:.0f}" for k, x in enumerate(B)))
    s = [B[(k + 5) % 21]["net"] - B[k]["net"] for k in range(16)]; print(f"moving the same schedule one week (5 sessions) later changes the result by Rs {np.mean(np.abs(s)):.0f} on average, at most {max(np.abs(s)):.0f}")
    print(f"\n{'one change at a time':42s} {'average':>8s} {'worst':>8s} {'best':>8s}  up/21  trades {'avg drop':>8s} {'worst drop':>10s}  by year")
    for m in names: o = res[m]; print(f"{m:42s} {avg(o, 'net'):8.0f} {min(x['net'] for x in o):8.0f} {max(x['net'] for x in o):8.0f}  {sum(x['net'] > 0 for x in o):2d}     {avg(o, 'n'):4.0f}  {avg(o, 'dd'):8.0f} {max(x['dd'] for x in o):10.0f}  {' '.join(f'{np.mean([x['yr'][y] for x in o]):.0f}' for y in ys)}")
