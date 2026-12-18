"""S5: VIX-gated NIFTY bull-put spread. Pre-registered in backtests/TRIALS.md. Usage: python -m src.research.run_vrp_gate --window is|oos"""
import argparse, random, yaml, numpy as np
from src.backtest.eod_spread import run
from src.backtest.metrics import summary
from src.backtest.run_eod_spread import load
from src.research.vrp import load as load_ind, rv

def gate_map(thresh=1.2):
    df = load_ind(); r = np.log(df["nifty"]).diff().values; g = {}
    for i in range(21, len(df)):   # signal for entry day i uses closes through day i-1 only
        iv = df["vix"].iloc[i - 1] / 100; back = rv(r[i - 20:i])
        g[df.index[i].strftime("%Y-%m-%d")] = bool(back > 0 and iv / back >= thresh)
    return g

def mult(rates, m):
    r = {k: (v * m if isinstance(v, (int, float)) else v) for k, v in rates.items()}; r["gst_pct"] = rates["gst_pct"]; return r

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--window", required=True); x = a.parse_args()
    rates = yaml.safe_load(open("config/costs.yaml")); data = load(); g = gate_map()
    if x.window == "is": lo, hi, expcut = "2024-11-21", "2025-12-31", "2025-12-31"
    else: lo, hi, expcut = "2026-01-01", "2026-12-18", "2026-12-18"
    def go(gate, m=1.0):
        t, sk = run(data, 0.02, 100, 0.05, mult(rates, m), entry_start=lo, entry_end=hi, entry_gate=gate)
        return [q for q in t if q["expiry"] <= expcut], sk
    base, _ = go(None); gated, sk = go(g); g2, _ = go(g, 2.0)
    cap = 500000
    print("BASELINE", summary([t["net"] for t in base], cap))
    print("GATED   ", summary([t["net"] for t in gated], cap), sk)
    print("GATED 2x costs net:", round(sum(t["net"] for t in g2)))
    ids = {t["entry"] for t in gated}
    print("gated entries:", sorted(ids)); print("skipped-by-gate trades' net (baseline trades not taken):", round(sum(t["net"] for t in base if t["entry"] not in ids)))
    pn = [t["net"] for t in base]; k = len(gated); gp = sum(t["net"] for t in gated); random.seed(7)
    if 0 < k <= len(pn):
        ge = sum(1 for _ in range(2000) if sum(random.sample(pn, k)) >= gp)
        print(f"C2 random subsets of size {k}: p(random >= gated net {gp:.0f}) = {ge/2000:.3f}; random median {np.median([sum(random.sample(pn,k)) for _ in range(2000)]):.0f}")
    print("losers:", [(t["entry"], round(t["net"])) for t in gated if t["net"] < 0])
