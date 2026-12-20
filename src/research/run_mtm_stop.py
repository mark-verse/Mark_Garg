"""S7: S1 bull-put spread + mark-to-market stop. Pre-registered in backtests/TRIALS.md. Usage: python -m src.research.run_mtm_stop --window is|oos"""
import argparse, yaml
from src.backtest.eod_spread import run
from src.backtest.metrics import summary
from src.backtest.run_eod_spread import load
from src.core import cache
from src.core.windows import partition

CODE = ["src/backtest/eod_spread.py", "src/core/costs.py", "src/backtest/fairvalue.py", "config/costs.yaml"]
DATA = ["data/raw/fo_idx/2*.csv"]
MULT = 3.0   # GUESS (pre-registered, single value, no sweep)

def mult(rates, m):
    r = {k: (v * m if isinstance(v, (int, float)) else v) for k, v in rates.items()}; r["gst_pct"] = rates["gst_pct"]; return r

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--window", required=True); x = a.parse_args()
    rates = yaml.safe_load(open("config/costs.yaml")); data = load()
    lo, hi = ("2024-11-21", "2025-12-31") if x.window == "is" else ("2026-01-01", "2026-12-18")
    def go(stop, m=1.0):
        k = cache.key("s7_run", dict(lo=lo, hi=hi, stop=stop, m=m, ver=1), CODE, DATA)
        return cache.cached(k, lambda: run(data, 0.02, 100, 0.05, mult(rates, m), entry_start=lo, entry_end=hi, mtm_stop_mult=stop))[0]
    (b_all, _), (s_all, sk), (s2_all, _) = go(None), go(MULT), go(MULT, 2.0)
    part = lambda ts: partition(ts, "2025-12-31", "2026-12-18")["is" if x.window == "is" else "oos"]
    base, stp, s2 = part(b_all), part(s_all), part(s2_all)
    print("EXCLUDED from both windows:", {k: [t["entry"] for t in v] for k, v in partition(s_all, "2025-12-31", "2026-12-18").items() if k in ("straddling", "unsettled") and v} or "none")
    cap = 500000
    print("BASELINE", summary([t["net"] for t in base], cap))
    print("STOP x%.1f" % MULT, summary([t["net"] for t in stp], cap), sk)
    print("STOP 2x costs net:", round(sum(t["net"] for t in s2)))
    base_by = {t["entry"]: t for t in base}
    fired = [t for t in stp if t["reason"] == "mtm_stop"]
    worse = [t for t in fired if t["net"] < base_by[t["entry"]]["net"]]   # stop locked a loss the baseline did better on
    print(f"stop fired on {len(fired)}/{len(stp)} trades; stopped trade ended worse than baseline same trade: {len(worse)}; better: {len(fired)-len(worse)}")
    for t in fired: print("  ", t["entry"], "exit", t["exit"], "stop net", round(t["net"]), "baseline net", round(base_by[t["entry"]]["net"]), "max_loss", round(t["max_loss"]))
    print("worst trade: baseline", round(min(t["net"] for t in base)), "stop", round(min(t["net"] for t in stp)))
