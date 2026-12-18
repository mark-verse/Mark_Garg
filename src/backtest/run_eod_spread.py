"""CLI: python -m src.backtest.run_eod_spread --otm 0.02 --width 100 --slip 0.05 --capital 500000
Loads data/raw/fo_idx/*.csv (NIFTY only), runs the EOD spread backtest, writes
backtests/results/<stamp>.csv and prints metrics. Results are EOD-only (see data/SOURCES.md)."""
import argparse, csv, datetime as dt, glob, json, pathlib, yaml
from src.backtest.eod_spread import run
from src.backtest.metrics import summary
from src.data.bhavcopy import NUM


def load(symbol="NIFTY", start=None, end=None):
    out = {}
    for p in sorted(glob.glob("data/raw/fo_idx/2*.csv")):
        for r in csv.DictReader(open(p)):
            if r["TckrSymb"] != symbol or r["FinInstrmTp"] != "IDO":
                continue
            if (start and r["TradDt"] < start) or (end and r["TradDt"] > end):
                continue
            for k in NUM:
                r[k] = float(r[k]) if r.get(k) not in (None, "") else None
            out.setdefault(r["TradDt"], []).append(r)
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--otm", type=float, required=True); a.add_argument("--width", type=float, required=True)
    a.add_argument("--slip", type=float, default=0.05); a.add_argument("--capital", type=float, required=True)
    a.add_argument("--start"); a.add_argument("--end"); a.add_argument("--cost-mult", type=float, default=1.0)
    a.add_argument("--edge", type=float, default=None, help="min credit/fair-value ratio (theta)")
    a.add_argument("--lookback", type=int, default=20); a.add_argument("--stop", action="store_true")
    a.add_argument("--entry-start"); a.add_argument("--entry-end"); a.add_argument("--tag", default="")
    x = a.parse_args()
    rates = yaml.safe_load(open("config/costs.yaml"))
    if x.cost_mult != 1.0:
        rates = {k: (v * x.cost_mult if isinstance(v, (int, float)) else v) for k, v in rates.items()}
        rates["gst_pct"] = rates["gst_pct"] / x.cost_mult  # GST rate itself is not a cost to stress
    data = load(start=x.start, end=x.end)
    trades, skipped = run(data, x.otm, x.width, x.slip, rates, min_edge_ratio=x.edge, vol_lookback=x.lookback,
                          spot_stop=x.stop, entry_start=x.entry_start, entry_end=x.entry_end)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    pathlib.Path("backtests/results").mkdir(parents=True, exist_ok=True)
    out = f"backtests/results/eod_spread_{x.tag or stamp}.csv"
    if trades:
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(trades[0])); w.writeheader(); w.writerows(trades)
    print(json.dumps({"args": vars(x), "days_loaded": len(data), "skipped": skipped,
                      "metrics": summary([t["net"] for t in trades], x.capital), "file": out if trades else None}, indent=1, default=str))
