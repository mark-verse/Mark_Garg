"""S8 driver: ORB on NIFTY 100 minute bars. Rules + gates fixed in backtests/TRIALS.md (S8 + Amendment 1).
  python -m src.research.run_orb --window train            # all 5 range cutoffs, TRAIN only (<= 2024-12-31)
  python -m src.research.run_orb --window test --R 0.01     # ONE run on TEST (>= 2025-01-01) with the cutoff chosen on TRAIN"""
import argparse, csv, random, sys, yaml
from collections import defaultdict
from src.backtest import orb, orb_portfolio
from src.backtest.metrics import summary
from src.backtest.orb_data import load_stock

GRID = [0.005, 0.0075, 0.01, 0.015, 0.02]
SPLIT = "2024-12-31"; CAPITAL = 50_000.0; RISK = 500.0
RATES = yaml.safe_load(open("config/costs.yaml"))
UNIV_FILE = "data/ref/s8_universe_20.txt"


def rates_x(m):
    r = dict(RATES)
    for k in r:
        if k.startswith("eq_"): r[k] = RATES[k] * m
    return r


def in_window(d, w): return d <= SPLIT if w == "train" else d > SPLIT


def collect(window, grid, keep_bars=False, slip=orb.SLIP):
    uni = list(csv.DictReader(open("data/ref/nifty100_universe.csv")))
    if UNIV_FILE:                                                  # Amendment 2: 20 finished stocks with >=70% usable days
        keep = set(open(UNIV_FILE).read().split()); uni = [u for u in uni if u["symbol"] in keep]
    plans = {R: defaultdict(list) for R in grid}          # R -> date -> [(symbol, Plan)]
    skips = {R: defaultdict(int) for R in grid}
    quality, kept = {}, {}
    for u in uni:
        days, st = load_stock(u["symbol"]); quality[u["symbol"]] = st
        for d, bars in days.items():
            if not in_window(d, window): continue
            for R in grid:
                p, why = orb.plan_day(bars, R, slip)
                if p: plans[R][d].append((u["symbol"], p))
                else: skips[R][why] += 1
                if p and keep_bars: kept[(d, u["symbol"])] = bars
    return plans, skips, quality, kept


def stage_a(plans, rates):
    out = []
    for d, c in sorted(plans.items()):
        for sym, p in c:
            q = orb.size(p, RISK, CAPITAL)
            if q < 1: continue
            out.append(dict(date=d, symbol=sym, **orb.settle(p, q, rates)))
    return out


def stage_b(plans, rates):
    out, sk = [], defaultdict(int)
    for d, c in sorted(plans.items()):
        t, s = orb_portfolio.run_day(c, CAPITAL, RISK, rates)
        out += [dict(date=d, **x) for x in t]
        for k, v in s.items(): sk[k] += v
    return out, dict(sk)


def show(label, trades, key="net"):
    s = summary([t[key] for t in trades], CAPITAL)
    print(f"  {label:34s} n={s['trades']:5d} net={s['net_pnl']:11.0f} PF={s['profit_factor'] if s['profit_factor'] is None else round(s['profit_factor'],2)} "
          f"win={s['win_rate']:.0%} avgW={s['avg_win']:.0f} avgL={s['avg_loss']:.0f} maxDD={s['max_dd_inr']:.0f} ({s['max_dd_pct']:.1f}%)" if s["trades"] else f"  {label}: no trades")
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--window", required=True); ap.add_argument("--R", type=float); x = ap.parse_args()
    if x.window == "test" and x.R is None: sys.exit("TEST needs the single cutoff chosen on TRAIN: --R")
    grid = GRID if x.window == "train" else [x.R]
    plans, skips, quality, kept = collect(x.window, grid, keep_bars=(x.window == "test"))
    tot = lambda k: sum(q[k] for q in quality.values())
    print(f"== {x.window.upper()}  stocks={len(quality)} stock-days seen={tot('days_seen')} usable={tot('usable')} partial(excluded)={tot('partial')} "
          f"corporate-action UNKNOWN(excluded)={tot('ca_unknown')} bars>=15:15 ignored={tot('bars_after_1514_ignored')} duplicates={tot('duplicate_minutes')}")
    nodata = [s for s, q in quality.items() if q["usable"] == 0]; print("stocks with NO usable day:", nodata or "none")
    results = {}
    for R in grid:
        print(f"-- range cutoff R={R:.2%}  skipped (in-window usable days): {dict(skips[R])}")
        A = stage_a(plans[R], RATES); B, skB = stage_b(plans[R], RATES)
        print("  stage-B portfolio skips:", skB)
        sa = show("A unconstrained, after costs", A); sa0 = show("A unconstrained, NO costs", [dict(net=t["gross"]) for t in A])
        sb = show("B portfolio, after costs", B); sb0 = show("B portfolio, NO costs", [dict(net=t["gross"]) for t in B])
        sb2 = show("B portfolio, 2x costs", stage_b(plans[R], rates_x(2))[0])
        print("  B total costs paid:", round(sum(t["costs"] for t in B)))
        print("  B exit reasons:", {k: sum(1 for t in B if t["reason"] == k) for k in ("stop", "gap_stop", "time")})
        results[R] = (sb, B, A)
    if x.window == "train":
        ok = {R: v[0]["net_pnl"] for R, v in results.items() if v[0]["trades"] >= 300}
        if not ok: print("SELECTION: INSUFFICIENT DATA (no cutoff has >= 300 stage-B TRAIN trades). No cutoff is chosen.")
        else:
            best = max(ok.items(), key=lambda kv: (kv[1], -kv[0]))[0]; print(f"SELECTION (best stage-B TRAIN net after costs with >=300 trades): R={best:.2%}  (all {len(grid)} variants are logged above)")
    else:
        R = x.R; sb, B, A = results[R]
        a_net = sum(t["net"] for t in A)
        random.seed(11); worse = 0; keys = {(t["date"], t["symbol"]): t for t in A}
        for _ in range(1000):
            tot_net = 0.0
            for d, c in plans[R].items():
                for sym, p in c:
                    q = orb.size(p, RISK, CAPITAL)
                    if q < 1: continue
                    rp = orb.plan_at(kept[(d, sym)], p.side, random.randrange(20, 330, 5), p.stop_dist)
                    if rp: tot_net += orb.settle(rp, orb.size(rp, RISK, CAPITAL), RATES)["net"]
            worse += tot_net >= a_net
        print(f"CONTROL random-entry (stage A basis, 1000 draws): p(random >= real) = {worse/1000:.3f}  (real stage-A net {a_net:.0f})")
        for s in (0.0, 0.001):
            p2, *_ = collect("test", [R], slip=s)
            print(f"SENSITIVITY slippage {s:.2%} (reported only, not used to choose):"); show("  B after costs", stage_b(p2[R], RATES)[0])
        sb2 = summary([t["net"] for t in stage_b(plans[R], rates_x(2))[0]], CAPITAL)
        gates = dict(net_pos=sb["net_pnl"] > 0, pf=(sb["profit_factor"] or 0) >= 1.3, costs2x_pos=sb2["net_pnl"] > 0, dd=sb["max_dd_pct"] <= 8.0, p=worse / 1000 <= 0.10)
        print("GATES:", gates, "->", "PASS (candidate; still needs >=20 forward paper trades)" if all(gates.values()) else "REJECTED")
