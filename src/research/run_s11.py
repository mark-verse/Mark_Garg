"""S11: bounded gap-fade family search. Rules, grid, selection and gates fixed in backtests/TRIALS.md (S11 PRE-REGISTRATION).
  python -m src.research.run_s11 --window train                  # all 24 variants, TRAIN only, cost cases A and B (C report-only)
  python -m src.research.run_s11 --window test --variant NAME    # ONE run on TEST for the finalist"""
import argparse, csv, itertools, random, sys
from collections import defaultdict
from datetime import date
from src.backtest import orb, intraday_alt as ia
from src.backtest.metrics import summary
from src.backtest.orb_data import load_stock
from src.research.run_orb import RATES, CAPITAL, RISK, rates_x, in_window, stage_a, stage_b, show

UNIV_FILE = "data/ref/s8_universe_20.txt"
GRID = {f"G{int(G*100)}_{sd}_m{m}_f{f}": dict(G=G, sides=sd, stop_frac=m, target_frac=f)
        for G, sd, m, f in itertools.product((0.02, 0.03), ("both", "long", "short"), (0.5, 1.0), (1.0, 0.5))}
CASES = {"A": RATES, "B": dict(RATES, eq_brokerage_pct=100.0), "C": dict(RATES, eq_brokerage_pct=0.03)}   # B: flat Rs 20 per order; C: Custom plan, report-only
YEARS_TRAIN = ("2021", "2022", "2023", "2024")


def collect(window, names, slip=orb.SLIP, keep_bars=False):
    syms = set(open(UNIV_FILE).read().split())
    uni = [u["symbol"] for u in csv.DictReader(open("data/ref/nifty100_universe.csv")) if u["symbol"] in syms]
    plans = {n: defaultdict(list) for n in names}; news = set(); kept = {}
    for sym in uni:
        days, _ = load_stock(sym); prev = prev_d = None; flags = []
        for d in sorted(days):
            bars = days[d]
            ok = prev is not None and (date.fromisoformat(d) - date.fromisoformat(prev_d)).days <= 5
            gap = (bars[0][0] / prev - 1) if ok else 0.0
            flags.append(abs(gap) >= 0.10)
            if abs(gap) >= 0.10 or (len(flags) > 1 and flags[-2]) or (len(flags) > 2 and flags[-3]): news.add((d, sym))
            if in_window(d, window):
                for n in names:
                    p, why = ia.plan_gap_fade(bars, prev if ok else None, slip=slip, **GRID[n])
                    if p: plans[n][d].append((sym, p)); kept[(d, sym)] = bars if keep_bars else None
            prev, prev_d = bars[-1][3], d
    return plans, news, kept


def metrics(plans, news):
    out = {}
    for case, rates in CASES.items():
        B, _ = stage_b(plans, rates); out[case] = (summary([t["net"] for t in B], CAPITAL), B)
    out["2xA"] = summary([t["net"] for t in stage_b(plans, rates_x(2))[0]], CAPITAL)
    B = out["A"][1]
    yr = {y: round(sum(t["net"] for t in B if t["date"].startswith(y))) for y in YEARS_TRAIN + ("2025", "2026")}
    wins = defaultdict(float)
    for t in B:
        if t["net"] > 0: wins[t["symbol"]] += t["net"]
    tot = sum(wins.values()) or 1.0
    out["edge"] = dict(year=yr, side={k: round(sum(t["net"] for t in B if t["side"] == s)) for k, s in (("long", 1), ("short", -1))},
                       top3=sorted(((round(v / tot, 2), k) for k, v in wins.items()), reverse=True)[:3],
                       top1_share=max(wins.values()) / tot if wins else 0.0,
                       news_trades=sum(1 for t in B if (t["date"], t["symbol"]) in news),
                       ex_top5=round(sum(sorted(t["net"] for t in B)[:-5])) if len(B) > 5 else None)
    return out


def finalist_ok(m):
    a, b, a2 = m["A"][0], m["B"][0], m["2xA"]
    base = lambda s: s["trades"] >= 300 and s["net_pnl"] > 0 and (s["profit_factor"] or 0) >= 1.3 and s["max_dd_pct"] <= 8.0
    yrs = sum(1 for y in YEARS_TRAIN if m["edge"]["year"][y] > 0)
    return base(a) and base(b) and a2["net_pnl"] > 0 and yrs >= 3 and m["edge"]["top1_share"] < 0.40


def line(n, m):
    a, b, c = m["A"][0], m["B"][0], m["C"][0]; f = lambda s: f"n={s['trades']:4d} net={s['net_pnl']:7.0f} PF={(s['profit_factor'] or 0):.2f} DD={s['max_dd_pct']:5.1f}%"
    return f"{n:18s} A[{f(a)}] B[{f(b)}] 2xA net={m['2xA']['net_pnl']:7.0f} | C(report) net={c['net_pnl']:7.0f} PF={(c['profit_factor'] or 0):.2f} | yrs+={sum(1 for y in YEARS_TRAIN if m['edge']['year'][y] > 0)} top1={m['edge']['top1_share']:.0%} {'FINALIST' if finalist_ok(m) else ''}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--window", required=True); ap.add_argument("--variant"); x = ap.parse_args()
    if x.window == "test" and x.variant not in GRID: sys.exit("TEST needs the single finalist chosen on TRAIN: --variant NAME")
    names = list(GRID) if x.window == "train" else [x.variant]
    plans, news, kept = collect(x.window, names, keep_bars=(x.window == "test"))
    res = {n: metrics(plans[n], news) for n in names}
    for n in names: print(line(n, res[n]))
    def edge(n):
        e = res[n]["edge"]; print(f"  EDGE {n}: net by year (case A) {e['year']} | by side {e['side']} | top-3 stocks' share of wins {e['top3']} | trades on news days {e['news_trades']} | net excluding 5 best trades {e['ex_top5']}")
    if x.window == "train":
        fin = [n for n in names if finalist_ok(res[n])]
        if not fin:
            best = max(names, key=lambda n: res[n]["B"][0]["net_pnl"]); print("SELECTION: NO FINALIST. S11 REJECTED on TRAIN; TEST untouched. Closest by case-B net (diagnostic only):"); edge(best)
        else:
            pick = max(fin, key=lambda n: res[n]["B"][0]["net_pnl"]); print("SELECTION: finalists", fin, "-> chosen", pick); edge(pick)
    else:
        n = x.variant; m = res[n]; a, b, a2 = m["A"][0], m["B"][0], m["2xA"]; A = stage_a(plans[n], RATES); a_net = sum(t["net"] for t in A)
        random.seed(11); worse = 0
        for _ in range(1000):
            tot = 0.0
            for d, c in plans[n].items():
                for sym, p in c:
                    if orb.size(p, RISK, CAPITAL) < 1: continue
                    rp = orb.plan_at(kept[(d, sym)], p.side, random.randrange(20, 330, 5), p.stop_dist)
                    if rp: tot += orb.settle(rp, orb.size(rp, RISK, CAPITAL), RATES)["net"]
            worse += tot >= a_net
        print(f"CONTROL random-entry (stage A, 1000 draws): p(random >= real) = {worse/1000:.3f} (real stage-A net {a_net:.0f})"); edge(n)
        ok = lambda s: s["net_pnl"] > 0 and (s["profit_factor"] or 0) >= 1.3 and s["max_dd_pct"] <= 8.0
        gates = dict(A=ok(a), B=ok(b), x2A=a2["net_pnl"] > 0, p=worse / 1000 <= 0.05)
        print("GATES:", gates, "->", "PASS (candidate; still needs >=20 forward paper trades)" if all(gates.values()) else "REJECTED")
