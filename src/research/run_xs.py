"""python -m src.research.run_xs --window is|oos [--perm N]
IS decisions 2025-03-03..2025-12-31 (exits <= 2025-12-31); OOS decisions 2026-01-01..2026-12-18 (exits <= data end). OOS: run once."""
import argparse, math, yaml, numpy as np
from src.research import xs_futures as xf

LOAD = {"is": ("2024-11-21", "2025-12-31"), "oos": ("2025-08-01", "2026-12-18")}
DEC = {"is": ("2025-03-03", "2025-12-31"), "oos": ("2026-01-01", "2026-12-18")}
N, Q, SLIP = 60, 6, 3.0


def idx(P, d, first=True):
    ds = [i for i, x in enumerate(P.days) if (x >= d if first else x <= d)]
    return ds[0] if first else ds[-1]


def ts_nifty(P, i0, i1, rates, slip_bps=3.0, sma=50):
    s = P.spot["NIFTY"]; ma = s.rolling(sma).mean()
    pos = (s > ma).astype(float).shift(1)          # decide at close t, hold from close t to t+1 return... lag-safe: use yesterday's decision
    r = np.log(s / s.shift(1))
    pnl = (pos * r).iloc[i0:i1 + 1].dropna()
    flips = (pos.diff().abs() > 0).iloc[i0:i1 + 1].sum()
    cost_each = (2 * slip_bps + 7.0) / 1e4          # entry+exit sides slippage + approx real costs per round trip (bps)
    net = pnl - 0  # costs charged per flip below
    net = net.copy(); flip_idx = (pos.diff().abs() > 0).iloc[i0:i1 + 1]
    net[flip_idx.reindex(net.index).fillna(False)] -= cost_each / 2
    bh = r.iloc[i0:i1 + 1].dropna()
    sd = net.std(ddof=1)
    return dict(n=len(net), flips=int(flips), mean_bps_day=net.mean() * 1e4, t=net.mean() / (sd / math.sqrt(len(net))) if sd > 0 else float("nan"),
                ann_ret=net.sum(), buyhold=bh.sum(), sharpe=net.mean() / sd * math.sqrt(252) if sd > 0 else float("nan"))


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--window", required=True); a.add_argument("--perm", type=int, default=0); x = a.parse_args()
    rates = yaml.safe_load(open("config/costs.yaml"))
    r2 = {k: (v * 2 if isinstance(v, (int, float)) and k != "gst_pct" else v) for k, v in rates.items()}
    df = xf.load_fut(*LOAD[x.window]); P = xf.Panel(df); sigs = xf.signals(P); uni = xf.universe(P, N)
    i0, i1 = idx(P, DEC[x.window][0]), idx(P, DEC[x.window][1], first=False)
    print(f"window {x.window}: {len(P.days)} days, {len(P.syms)} symbols, decisions idx {i0}..{i1} ({P.days[i0]}..{P.days[i1]})")
    print("| signal | n | net bps/period | gross bps | t | hit | Sharpe | avg-offset net bps | 2x cost net bps | lag0 net bps | perm p | dropped legs |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, sig in sigs.items():
        H = xf.HOLD[name]
        per, dr = xf.run_signal(P, sig, uni, H, Q, 1, rates, SLIP, i0, i1, 0)
        st = xf.stats(per, H)
        offs = [xf.stats(xf.run_signal(P, sig, uni, H, Q, 1, rates, SLIP, i0, i1, o)[0], H).get("mean_bps", float("nan")) for o in range(H)]
        c2 = xf.stats(xf.run_signal(P, sig, uni, H, Q, 1, r2, 2 * SLIP, i0, i1, 0)[0], H).get("mean_bps", float("nan"))
        l0 = xf.stats(xf.run_signal(P, sig, uni, H, Q, 0, rates, SLIP, i0, i1, 0)[0], H).get("mean_bps", float("nan"))
        p = ""
        if x.perm:
            ge = 0
            for sd in range(x.perm):
                pp, _ = xf.run_signal(P, sig, uni, H, Q, 1, rates, SLIP, i0, i1, 0, shuffle_seed=sd)
                ge += (xf.stats(pp, H).get("mean_bps", -1e9) >= st.get("mean_bps", 1e9))
            p = f"{(ge + 1) / (x.perm + 1):.3f}"
        if st["n"] < 3:
            print(f"| {name} | {st['n']} | – |"); continue
        print(f"| {name} | {st['n']} | {st['mean_bps']:+.1f} | {st['gross_bps']:+.1f} | {st['t']:+.2f} | {st['hit']:.0%} | {st['sharpe']:+.2f} | {np.nanmean(offs):+.1f} | {c2:+.1f} | {l0:+.1f} | {p} | {dr} |")
    t = ts_nifty(P, i0, i1, rates)
    print("\nTS-NIFTY trend (long NIFTY index if close>50d SMA, else flat; NIFTY index returns as futures proxy):", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in t.items()})
