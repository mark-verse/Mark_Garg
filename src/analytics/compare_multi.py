"""S2 (cross-sectional multi-underlying credit spread) comparison runner.
python -m src.analytics.compare_multi --window is|oos [--sens] [--seeds N]
IS: entries 2024-12-23..2025-12-31 (exits clipped to <= 2025-12-31 by data end); OOS: entries 2026-01-01..2026-12-04 (exits <= 2026-12-18).
Entries stop ~10 trading days before data end so every trade can close with real marks."""
import argparse, math, statistics, yaml, json
from src.backtest import multi_spread as ms
from src.backtest.metrics import summary

W = {"is": dict(load=("2024-11-21", "2025-12-31"), entry=("2024-12-23", "2025-12-12")),
     "oos": dict(load=("2025-11-01", "2026-12-18"), entry=("2026-01-01", "2026-12-04"))}
CAP = ms.DEFAULT["capital"]
INDICES = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50"}


def line(name, tr, f=None):
    if not tr:
        return f"| {name} | 0 | – | – | – | – | – | – | – |"
    m = summary([t["net"] for t in tr], CAP)
    pf = "inf" if m["profit_factor"] == math.inf else f"{m['profit_factor']:.2f}"
    r = statistics.mean(t["R"] for t in tr)
    return (f"| {name} | {m['trades']} | {m['net_pnl']:+,.0f} | {m['expectancy']:+,.0f} | {r:+.3f} | {pf} | "
            f"{m['win_rate']:.0%} | {m['avg_loss']:,.0f} | {m['max_dd_inr']:,.0f} ({m['max_dd_pct']:.1f}%) |")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--window", required=True); a.add_argument("--sens", action="store_true")
    a.add_argument("--seeds", type=int, default=10); x = a.parse_args()
    w = W[x.window]; rates = yaml.safe_load(open("config/costs.yaml"))
    days, book = ms.load_all(*w["load"]); es, ee = w["entry"]
    print(f"days {len(days)}, (day,symbol) books {len(book)}, symbols {len({s for _,s in book})}")
    print("| variant | trades | net ₹ | exp ₹/tr | exp R | PF | win | avg loss ₹ | maxDD ₹ (% of ₹10L) |\n|---|---|---|---|---|---|---|---|---|")
    res = {}
    def go(name, **kw):
        tr, f = ms.simulate(days, book, rates, es, ee, **kw); res[name] = (tr, f); print(line(name, tr)); return tr, f
    go("M0 rank by edge")
    go("M2 rank + stop 0.6", stop_frac=0.6)
    go("M3 rank, edge>=1.0", min_edge=1.0)
    go("M5 NIFTY only", universe={"NIFTY"})
    go("M6 indices only", universe=INDICES)
    go("M7 stocks only", universe=set(s for (_, s) in book) - INDICES)
    nets, pfs = [], []
    for sd in range(x.seeds):
        tr, _ = ms.simulate(days, book, rates, es, ee, mode="random", seed=sd)
        m = summary([t["net"] for t in tr], CAP); nets.append(m["net_pnl"]); pfs.append(m["profit_factor"])
    print(f"| M1 RANDOM control ({x.seeds} seeds) | – | net: median {statistics.median(nets):+,.0f}, min {min(nets):+,.0f}, max {max(nets):+,.0f} | | | PF median {statistics.median(pfs):.2f} | | | |")
    print("seeds nets:", [round(n) for n in nets])
    if x.sens:
        for name, kw in [("z_short 0.8", dict(z_short=0.8)), ("z_short 1.2", dict(z_short=1.2)), ("hold 3", dict(hold=3)),
                         ("hold 8", dict(hold=8)), ("slip 5%", dict(slip=0.05)), ("slip 15%", dict(slip=0.15)), ("lookback 15", dict(lookback=15)),
                         ("lookback 30", dict(lookback=30)), ("max_positions 1", dict(max_positions=1))]:
            go("M0 " + name, **kw)
        r2 = {k: (v * 2 if isinstance(v, (int, float)) and k != "gst_pct" else v) for k, v in rates.items()}
        tr, _ = ms.simulate(days, book, r2, es, ee); print(line("M0 2x costs", tr))
    tr, f = res["M0 rank by edge"]
    print("M0 skips/data failures:", f)
    if tr:
        by = {}
        for t in tr: by.setdefault(t["sym"], []).append(t["net"])
        top = sorted(by.items(), key=lambda kv: -len(kv[1]))[:8]
        print("most-traded underlyings:", [(k, len(v), round(sum(v))) for k, v in top])
        print("distinct underlyings traded:", len(by), "| puts:", sum(t["side"]=="PE" for t in tr), "calls:", sum(t["side"]=="CE" for t in tr),
              "| reasons:", {r: sum(t["reason"]==r for t in tr) for r in {t["reason"] for t in tr}})
