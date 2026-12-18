"""Run S1 variants on one window and print a markdown comparison + per-trade diff vs a reference.
python -m src.analytics.compare --window is|oos [--stress]
Windows: IS = entries 2024-11-21..2025-12-31 with expiry <= 2025-12-31.
         OOS = entries 2026-01-01.. with expiry <= 2026-12-18 (data end). Run once; see TRIALS.md."""
import argparse, json, yaml, math
from src.backtest.run_eod_spread import load
from src.backtest.eod_spread import run
from src.backtest.metrics import summary

W = {"is": dict(load=("2024-11-21", "2025-12-31"), entry=("2024-11-21", "2025-12-31")),
     "oos": dict(load=("2025-11-01", "2026-12-18"), entry=("2026-01-01", "2026-12-18"))}
CAP = 500000.0


def cfg_run(data, rates0, otm=0.02, width=100, slip=0.05, edge=None, lb=20, stop=False, costm=1.0, entry=None):
    rates = dict(rates0)
    if costm != 1.0:
        rates = {k: (v * costm if isinstance(v, (int, float)) else v) for k, v in rates.items()}
        rates["gst_pct"] = rates0["gst_pct"]
    return run(data, otm, width, slip, rates, min_edge_ratio=edge, vol_lookback=lb, spot_stop=stop,
               entry_start=entry[0], entry_end=entry[1])


def row(name, trades, skipped):
    m = summary([t["net"] for t in trades], CAP)
    if not trades:
        return f"| {name} | 0 | – | – | – | – | – | – |"
    pf = "inf" if m["profit_factor"] == math.inf else f"{m['profit_factor']:.2f}"
    return (f"| {name} | {m['trades']} | {m['net_pnl']:+,.0f} | {m['expectancy']:+,.0f} | {pf} | "
            f"{m['win_rate']:.0%} | {m['avg_loss']:,.0f} | {m['max_dd_inr']:,.0f} |")


def diff(ref, var):
    rk = {t["entry"]: t for t in ref}; vk = {t["entry"]: t for t in var}
    kept = [rk[e] for e in rk if e in vk and abs(rk[e]["net"] - vk[e]["net"]) < 1e-9]
    changed = [(rk[e], vk[e]) for e in rk if e in vk and abs(rk[e]["net"] - vk[e]["net"]) >= 1e-9]
    removed = [rk[e] for e in rk if e not in vk]
    return kept, changed, removed


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--window", required=True); a.add_argument("--stress", action="store_true")
    a.add_argument("--sens", action="store_true"); x = a.parse_args()
    w = W[x.window]; rates = yaml.safe_load(open("config/costs.yaml"))
    data = load(start=w["load"][0], end=w["load"][1]); en = w["entry"]
    hdr = "| variant | trades | net ₹ | exp ₹/tr | PF | win | avg loss ₹ | maxDD ₹ |\n|---|---|---|---|---|---|---|---|"
    print(hdr)
    res = {}
    for name, kw in [("V0 baseline", {}), ("V0e like-for-like (theta=0)", dict(edge=0.0)),
                     ("V1 stop", dict(stop=True)), ("V2 edge θ=1.0 L=20", dict(edge=1.0)),
                     ("V3 edge+stop", dict(edge=1.0, stop=True)),
                     ("V4 width 50", dict(width=50))]:
        t, s = cfg_run(data, rates, entry=en, **kw); res[name] = t; print(row(name, t, s))
    if x.sens:
        for name, kw in [("V2 θ=0.8", dict(edge=0.8)), ("V2 θ=1.2", dict(edge=1.2)),
                         ("V2 L=15", dict(edge=1.0, lb=15)), ("V2 L=30", dict(edge=1.0, lb=30))]:
            t, s = cfg_run(data, rates, entry=en, **kw); print(row(name, t, s))
    if x.stress:
        for tag, base in [("V0e", dict(edge=0.0)), ("V2", dict(edge=1.0))]:
            for sname, kw in [("otm 1.6%", dict(otm=0.016)), ("otm 2.4%", dict(otm=0.024)),
                              ("slip 10%", dict(slip=0.10)), ("2x costs", dict(costm=2.0))]:
                t, s = cfg_run(data, rates, entry=en, **{**base, **kw}); print(row(f"{tag} {sname}", t, s))
    ref, var = res["V0e like-for-like (theta=0)"], res["V2 edge θ=1.0 L=20"]
    kept, changed, removed = diff(ref, var)
    print(f"\nV2 vs V0e per-trade: kept unchanged {len(kept)} (net {sum(t['net'] for t in kept):+,.0f}), "
          f"changed {len(changed)}, removed {len(removed)} (net {sum(t['net'] for t in removed):+,.0f}; "
          f"winners removed {sum(1 for t in removed if t['net']>0)}, losers removed {sum(1 for t in removed if t['net']<=0)})")
    for t in removed:
        if t["net"] <= 0: print("  removed loser:", t["entry"], round(t["net"]), "edge", round(t["edge"] or 0, 2) if t["edge"] else None)
    print("V0 losers:", [(t["entry"], round(t["net"])) for t in res["V0 baseline"] if t["net"] <= 0])
