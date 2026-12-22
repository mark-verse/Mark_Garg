"""S13 BIGMOVE (rules fixed in backtests/TRIALS.md). python -m src.research.run_s13 train | 2024 V | test V | fresh V   (V like s0.5_k1)"""
import glob, itertools, os, random, sys
import numpy as np
from src.backtest import orb, intraday_alt as ia
from src.backtest.metrics import summary
from src.research import panel
from src.research.run_orb import RATES, CAPITAL, RISK, rates_x
from src.research.run_s11 import CASES
EI, Z, MIN_ORDER = 60, 1.5, 15_000.0
VAR = {f"s{s}_k{k}": (s, k) for s, k in itertools.product((0.5, 1.0), (1, 2))}
WIN = {"train": ("2021-01-01", "2023-12-31"), "2024": ("2024-01-01", "2024-12-31"), "test": ("2025-01-01", "2026-12-18"), "fresh": ("2021-01-01", "2026-12-18")}
_px = {}


def bars(sym, row):
    if sym not in _px: _px[sym] = np.load(f"data/raw/cache/{sym}.npz")["px"]
    return _px[sym][row]


def signals(P, lo, hi):
    P = P[(P.date >= lo) & (P.date <= hi) & P.gap.notna() & (P.atr > 0)]
    z = (P[f"o{EI}"] / P.prev_adj - 1) / P.atr; P = P.assign(z=z)[z.abs() >= Z]
    return P.sort_values(["date", "z"], key=lambda c: -c.abs() if c.name == "z" else c)


def plan(b, side, dist_pct, slip, ei=EI):
    raw = b[ei][0]; entry = raw * (1 + side * slip)
    return ia._run(b, side, ei, entry * (1 - side * dist_pct), None, slip, 0.0)[0]


def trades(S, v, rates, slip=orb.SLIP, lev=1.0, rng=None):
    stop, k = VAR[v]; out = []
    for d, g in S.groupby("date", sort=True):
        for r in g.head(k).itertuples():
            side = 1 if r.z > 0 else -1; b = bars(r.sym, r.row)
            p = plan(b, side, stop * r.atr, slip, EI if rng is None else rng.randrange(20, 326))
            if p is None: continue
            q = min(int(RISK // p.stop_dist), int(CAPITAL * lev / k // p.entry_px))
            if q < 1 or q * p.entry_px < MIN_ORDER: continue
            out.append(dict(date=d, symbol=r.sym, side=side, reason=p.exit_reason, notional=q * p.entry_px, **orb.settle(p, q, rates)))
    return out


def show(lab, T):
    if not T: print(f"  {lab:34s} no trades"); return None
    s = summary([t["net"] for t in T], CAPITAL); n = sum(t["notional"] for t in T)
    print(f"  {lab:34s} n={s['trades']:4d} gross={sum(t['gross'] for t in T):8.0f} costs={sum(t['costs'] for t in T):7.0f} net={s['net_pnl']:8.0f} PF={s['profit_factor'] or 0:.2f} win={s['win_rate']:.0%} "
          f"avgW={s['avg_win']:.0f} avgL={s['avg_loss']:.0f} DD={s['max_dd_pct']:.1f}% netbp={sum(t['net'] for t in T)/n*1e4:.1f}"); return s


def full(S, v):
    A = trades(S, v, RATES); a = show("A standard", A); b = show("B flat Rs 20", trades(S, v, CASES["B"])); x2 = show("2x costs", trades(S, v, rates_x(2)))
    show("report: 0.03% brokerage", trades(S, v, CASES["C"])); show("report: up to 2x cash", trades(S, v, RATES, lev=2.0)); show("report: slippage 0.10%", trades(S, v, RATES, slip=0.001))
    yr = sorted({t["date"][:4] for t in A}); print("  by year:", {y: (sum(t["date"][:4] == y for t in A), round(sum(t["net"] for t in A if t["date"][:4] == y))) for y in yr},
        "| long/short:", [round(sum(t["net"] for t in A if t["side"] == s)) for s in (1, -1)], "| exits:", {r: sum(t["reason"] == r for t in A) for r in {t["reason"] for t in A}})
    w = {}; [w.__setitem__(t["symbol"], w.get(t["symbol"], 0) + t["net"]) for t in A]; top = sorted(w.items(), key=lambda k: -k[1])[:4]
    print("  top stocks:", [(k, round(x)) for k, x in top], "| net without 5 best trades:", round(sum(sorted(t["net"] for t in A)[:-5])))
    rng = random.Random(11); real = sum(t["net"] for t in A); ge = sum(sum(t["net"] for t in trades(S, v, RATES, rng=rng)) >= real for _ in range(1000)); print(f"  random entry time control p={ge/1000:.3f}")
    ok = lambda s: s and s["net_pnl"] > 0 and (s["profit_factor"] or 0) >= 1.3 and s["max_dd_pct"] <= 8
    print("  GATES:", dict(A=bool(ok(a)), B=bool(ok(b)), x2=x2["net_pnl"] > 0, p=ge / 1000 <= 0.05))


if __name__ == "__main__":
    w = sys.argv[1]; U60 = open("data/ref/s12_universe_60.txt").read().split()
    syms = U60 if w != "fresh" else sorted(set(os.path.basename(f)[:-4] for f in glob.glob("data/raw/cache/*.npz")) - set(U60))
    S = signals(panel.build(syms), *WIN[w]); print(f"== {w} {WIN[w]} stocks={len(syms)} signals={len(S)} on {S.date.nunique()} days")
    if w == "train":
        for v in VAR: print("--", v); show("A standard", trades(S, v, RATES)); show("B flat Rs 20", trades(S, v, CASES["B"]))
        best = max(VAR, key=lambda v: sum(t["net"] for t in trades(S, v, RATES))); print("SELECTED", best); full(S, best)
    else: full(S, sys.argv[2])
