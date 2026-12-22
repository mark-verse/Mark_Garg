"""S9 (gap fade, G in {1,2,3}%) and S10 (open=low/high) driver. Rules + gates fixed in backtests/TRIALS.md (S9/S10 PRE-REGISTRATION).
  python -m src.research.run_alt --window train                 # all 4 variants, TRAIN only (<= 2024-12-31)
  python -m src.research.run_alt --window test --variant gap2   # ONE run on TEST for the finalist chosen on TRAIN"""
import argparse, csv, random, sys
from collections import defaultdict
from datetime import date
from src.backtest import orb, orb_portfolio, intraday_alt as ia
from src.backtest.orb_data import load_stock
from src.research.run_orb import RATES, SPLIT, CAPITAL, RISK, rates_x, in_window, stage_a, stage_b, show
from src.backtest.metrics import summary

VARIANTS = {"gap1": ("gap", 0.01), "gap2": ("gap", 0.02), "gap3": ("gap", 0.03), "open_extreme": ("oe", None)}
UNIV_FILE = "data/ref/s8_universe_20.txt"


def collect(window, names, keep_bars=False, slip=orb.SLIP):
    syms = set(open(UNIV_FILE).read().split()) if UNIV_FILE else None
    uni = [u for u in csv.DictReader(open("data/ref/nifty100_universe.csv")) if syms is None or u["symbol"] in syms]
    plans = {n: defaultdict(list) for n in names}; skips = {n: defaultdict(int) for n in names}; kept = {}
    for u in uni:
        days, st = load_stock(u["symbol"]); prev = None; prev_d = None
        for d in sorted(days):
            bars = days[d]
            ok_prev = prev is not None and (date.fromisoformat(d) - date.fromisoformat(prev_d)).days <= 5
            if in_window(d, window):
                for n in names:
                    kind, G = VARIANTS[n]
                    p, why = (ia.plan_gap_fade(bars, prev if ok_prev else None, G, slip) if kind == "gap" else ia.plan_open_extreme(bars, slip))
                    if p: plans[n][d].append((u["symbol"], p)); kept[(d, u["symbol"])] = bars if keep_bars else None
                    else: skips[n][why] += 1
            prev, prev_d = bars[-1][3], d
    return plans, skips, kept


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--window", required=True); ap.add_argument("--variant"); x = ap.parse_args()
    if x.window == "test" and x.variant not in VARIANTS: sys.exit("TEST needs the single finalist chosen on TRAIN: --variant")
    names = list(VARIANTS) if x.window == "train" else [x.variant]
    plans, skips, kept = collect(x.window, names, keep_bars=(x.window == "test"))
    lowbrok = dict(RATES, eq_brokerage_pct=0.03)
    results = {}
    for n in names:
        print(f"-- {n}  {x.window.upper()}  skipped usable stock-days: {dict(skips[n])}")
        A = stage_a(plans[n], RATES); B, skB = stage_b(plans[n], RATES)
        print("  stage-B portfolio skips:", skB)
        show("A unconstrained, after costs", A); show("A unconstrained, NO costs", [dict(net=t["gross"]) for t in A])
        sb = show("B portfolio, after costs", B); show("B portfolio, NO costs", [dict(net=t["gross"]) for t in B])
        sb2 = show("B portfolio, 2x costs", stage_b(plans[n], rates_x(2))[0])
        show("B (report-only) brokerage 0.03%", stage_b(plans[n], lowbrok)[0])
        print("  B total costs paid:", round(sum(t["costs"] for t in B)), " exit reasons:", {k: sum(1 for t in B if t["reason"] == k) for k in ("stop", "gap_stop", "target", "time")})
        results[n] = (sb, sb2, B, A)
    if x.window == "train":
        fin = {n: v[0]["net_pnl"] for n, v in results.items() if v[0]["trades"] >= 300 and v[0]["net_pnl"] > 0 and (v[0]["profit_factor"] or 0) >= 1.3 and v[1]["net_pnl"] > 0}
        if not fin: print("SELECTION: NO FINALIST (none has >=300 trades, net>0, PF>=1.3 and 2x-cost net>0 on TRAIN). All variants REJECTED; TEST untouched.")
        else: print("SELECTION: finalist =", max(fin.items(), key=lambda kv: kv[1])[0], "(of", sorted(fin), ")")
    else:
        n = x.variant; sb, sb2, B, A = results[n]; a_net = sum(t["net"] for t in A)
        random.seed(11); worse = 0
        for _ in range(1000):
            tot = 0.0
            for d, c in plans[n].items():
                for sym, p in c:
                    if orb.size(p, RISK, CAPITAL) < 1: continue
                    rp = orb.plan_at(kept[(d, sym)], p.side, random.randrange(20, 330, 5), p.stop_dist)
                    if rp: tot += orb.settle(rp, orb.size(rp, RISK, CAPITAL), RATES)["net"]
            worse += tot >= a_net
        print(f"CONTROL random-entry (stage A basis, 1000 draws): p(random >= real) = {worse/1000:.3f} (real stage-A net {a_net:.0f})")
        for s in (0.0, 0.001):
            p2, *_ = collect("test", [n], slip=s); print(f"SENSITIVITY slippage {s:.2%} (reported only):"); show("  B after costs", stage_b(p2[n], RATES)[0])
        gates = dict(net_pos=sb["net_pnl"] > 0, pf=(sb["profit_factor"] or 0) >= 1.3, costs2x_pos=sb2["net_pnl"] > 0, dd=sb["max_dd_pct"] <= 8.0, p=worse / 1000 <= 0.05)
        print("GATES:", gates, "->", "PASS (candidate; still needs >=20 forward paper trades)" if all(gates.values()) else "REJECTED")
