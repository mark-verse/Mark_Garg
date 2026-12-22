"""Side-by-side cost comparison for the strategies already pre-registered (S8 ORB R=0.50%, S9 gap fade 1/2/3%, S10 open=low/high).
No selection, no tuning: same trades, only the brokerage rule changes. Cases (everything else per config/costs.yaml, Angel One public rates):
  NOCOST  gross P&L, no charges at all
  FLAT20  brokerage = Rs 20 flat per executed order
  PCT01   brokerage = 0.1% of order value (no Rs 20 cap, min Rs 5)
  STD     brokerage = lower of Rs 20 or 0.1% (min Rs 5): Angel One's published standard plan
Windows: TRAIN 2021-2024 for all; S8 also TEST 2025-2026 (that test window is already spent for S8; shown for information only)."""
import sys
from src.backtest.metrics import summary
from src.research import run_orb, run_alt
from src.research.run_orb import RATES, CAPITAL, stage_b

CASES = {"FLAT20": dict(RATES, eq_brokerage_pct=100.0),
         "PCT01": dict(RATES, eq_brokerage_per_order=1e12, eq_brokerage_pct=0.1),
         "STD": RATES}


def row(label, plans):
    out = {}
    base, _ = stage_b(plans, RATES)
    gross = sum(t["gross"] for t in base)
    print(f"\n{label}: trades={len(base)}  gross P&L before any charge = {gross:,.0f}")
    print(f"  {'case':8s}{'net after costs':>16s}{'total costs':>13s}{'PF':>7s}{'win%':>6s}{'avg win':>9s}{'avg loss':>9s}{'max DD':>16s}{'end capital':>13s}")
    for name, rates in CASES.items():
        B, _ = stage_b(plans, rates); s = summary([t["net"] for t in B], CAPITAL); c = sum(t["costs"] for t in B)
        print(f"  {name:8s}{s['net_pnl']:16,.0f}{c:13,.0f}{(s['profit_factor'] or 0):7.2f}{s['win_rate']*100:6.0f}{s['avg_win']:9.0f}{s['avg_loss']:9.0f}{s['max_dd_inr']:10,.0f} ({s['max_dd_pct']:.0f}%){CAPITAL + s['net_pnl']:13,.0f}")


if __name__ == "__main__":
    pl, *_ = run_orb.collect("train", [0.005]); row("S8 ORB R=0.50%  TRAIN 2021-2024", pl[0.005])
    pl, *_ = run_orb.collect("test", [0.005]); row("S8 ORB R=0.50%  TEST 2025-2026 (already used once; information only)", pl[0.005])
    names = ["gap1", "gap2", "gap3", "open_extreme"]
    pl, sk, _ = run_alt.collect("train", names)
    for n in names: row(f"{'S9 gap fade ' + n[3:] + '%' if n.startswith('gap') else 'S10 open=low/high'}  TRAIN 2021-2024", pl[n])
