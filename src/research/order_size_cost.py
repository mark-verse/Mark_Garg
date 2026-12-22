"""Diagnostic (no selection): S9 gap 2% and S8 ORB portfolio trades on 60 stocks, TRAIN 2021-2024, split by order size: what do costs take at each size?"""
import sys
from src.research import run_orb, run_alt
from src.research.run_orb import RATES, stage_b
U = "data/ref/s12_universe_60.txt"; run_orb.UNIV_FILE = run_alt.UNIV_FILE = U
pl = run_alt.collect("train", ["gap2"])[0]["gap2"] if sys.argv[1] == "gap2" else run_orb.collect("train", [0.005])[0][0.005]
B, _ = stage_b(pl, RATES); px = {(d, s): p.entry_px for d, c in pl.items() for s, p in c}
print(sys.argv[1], "trades", len(B))
for a, b in ((0, 5e3), (5e3, 15e3), (15e3, 30e3), (30e3, 1e9)):
    T = [(t, px[(t["date"], t["symbol"])] * t["qty"]) for t in B]; T = [(t, n) for t, n in T if a <= n < b]
    if T: N = sum(n for _, n in T); print(f"  order Rs {a:>6.0f}-{b if b<1e9 else 50000:>6.0f}: n={len(T):4d} gross={sum(t['gross'] for t,_ in T):8.0f} costs={sum(t['costs'] for t,_ in T):7.0f} net={sum(t['net'] for t,_ in T):8.0f} cost={sum(t['costs'] for t,_ in T)/N*1e4:5.1f}bp gross={sum(t['gross'] for t,_ in T)/N*1e4:5.1f}bp")
