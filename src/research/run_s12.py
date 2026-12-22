"""S12: frozen strategies + four pre-registered gap-fade fixes on 60 stocks. Rules in backtests/TRIALS.md (S12 PRE-REGISTRATION)."""
import os, random, statistics, sys
from collections import defaultdict
from datetime import date
from src.backtest import orb, intraday_alt as ia
from src.backtest.metrics import summary
from src.backtest.orb_data import load_stock
from src.research import run_orb, run_alt, run_s11
from src.research.run_orb import RATES, CAPITAL, RISK, stage_a, stage_b

U60, U20 = os.environ.get("S12_UNIV", "data/ref/s12_universe_60.txt"), "data/ref/s8_universe_20.txt"
FIXES = [f"{k}_G{g}" for k in ("F_MKT", "F_IDIO", "F_TOP1", "F_CONFIRM") for g in (2, 3)]
CONFIRM_IDX = 15          # 09:30 bar


def plan_confirm(bars, prev, G, slip=orb.SLIP):
    p, why = ia.plan_gap_fade(bars, prev, G, slip)          # same gap / corporate-action filters
    if why in ("bad_day", "no_prev", "ca_suspect", "no_gap"): return None
    o0 = bars[0][0]; side = -1 if o0 > prev else 1
    if (bars[CONFIRM_IDX - 1][3] - o0) * side <= 0: return None
    raw = bars[CONFIRM_IDX][0]; entry = raw * (1 + side * slip)
    stop = entry - side * 0.5 * abs(o0 - prev)
    return ia._run(bars, side, CONFIRM_IDX, stop, o0 + side * abs(o0 - prev), slip, -abs(o0 / prev - 1))[0]


def fix_plans(window):
    syms = open(U60).read().split(); data = {}; gaps = defaultdict(dict)
    for sym in syms:
        days, _ = load_stock(sym); prev = prev_d = None
        for d in sorted(days):
            if prev is not None and (date.fromisoformat(d) - date.fromisoformat(prev_d)).days <= 5 and run_orb.in_window(d, window) \
                    and not ia.looks_like_corporate_action(prev, days[d][0][0]):
                data[(d, sym)] = (days[d], prev); gaps[d][sym] = days[d][0][0] / prev - 1
            prev, prev_d = days[d][-1][3], d
    out = {n: defaultdict(list) for n in FIXES}; kept = {}
    for d, g in gaps.items():
        med = statistics.median(g.values()); top = max(g, key=lambda s: (abs(g[s]), s))
        for sym, gap in g.items():
            bars, prev = data[(d, sym)]
            for G in (2, 3):
                if abs(gap) < G / 100: continue
                base, _ = ia.plan_gap_fade(bars, prev, G / 100)
                cond = dict(F_MKT=abs(med) >= 0.005 and med * gap > 0, F_IDIO=abs(gap - med) >= G / 100, F_TOP1=sym == top)
                for k, ok in cond.items():
                    if ok and base: out[f"{k}_G{G}"][d].append((sym, base))
                c = plan_confirm(bars, prev, G / 100)
                if c: out[f"F_CONFIRM_G{G}"][d].append((sym, c))
                kept[(d, sym)] = bars
    return out, kept


def split(B, old):
    out = []
    for label, keep in (("orig20", True), ("new", False)):
        x = [t["net"] for t in B if (t["symbol"] in old) is keep]
        if not x: continue                                   # e.g. a universe without the original 20
        s = summary(x, CAPITAL)
        out.append(f"{label}: n={s['trades']} net={s['net_pnl']:.0f} PF={(s['profit_factor'] or 0):.2f}")
    return " | ".join(out)


if __name__ == "__main__":
    old = set(open(U20).read().split())
    run_orb.UNIV_FILE = run_alt.UNIV_FILE = run_s11.UNIV_FILE = U60

    def baseline(label, plans):
        B, _ = stage_b(plans, RATES); A = stage_a(plans, RATES)
        g = sum(t["gross"] for t in B); c = sum(t["costs"] for t in B)
        print(f"\n{label}: portfolio trades={len(B)} gross={g:,.0f} costs={c:,.0f} | every-signal trades={len(A)} gross={sum(t['gross'] for t in A):,.0f} net={sum(t['net'] for t in A):,.0f}")
        for case in ("A", "B"):
            T, _ = stage_b(plans, run_s11.CASES[case]); s = summary([t["net"] for t in T], CAPITAL)
            print(f"  case {case}: net={s['net_pnl']:,.0f} end={CAPITAL + s['net_pnl']:,.0f} PF={(s['profit_factor'] or 0):.2f} win={s['win_rate']:.0%} DD={s['max_dd_pct']:.0f}%")
        print("  by year (A):", {y: round(sum(t['net'] for t in B if t['date'].startswith(y))) for y in run_s11.YEARS_TRAIN}, "|", split(B, old))
        sys.stdout.flush()

    pl, *_ = run_orb.collect("train", [0.005]); baseline("S8 ORB R=0.50%", pl[0.005]); del pl
    names = ["gap1", "gap2", "gap3", "open_extreme"]
    pl, _, _ = run_alt.collect("train", names)
    for n in names: baseline(n, pl[n])
    del pl

    plans, news, _ = run_s11.collect("train", list(run_s11.GRID))
    fixes, _ = fix_plans("train"); plans.update(fixes)
    res = {}
    print("\n== 24 S11 variants + 8 fixes (stage B) ==")
    for n in plans:
        res[n] = run_s11.metrics(plans[n], news); print(run_s11.line(n, res[n])); print("     ", split(res[n]["A"][1], old)); sys.stdout.flush()
    fin = [n for n in res if run_s11.finalist_ok(res[n])]
    print("\nFINALISTS:", fin or "NONE (TEST untouched)")
    for n in sorted(res, key=lambda n: -res[n]["B"][0]["net_pnl"])[:3]:
        e = res[n]["edge"]; print(f"  EDGE {n}: years {e['year']} side {e['side']} top3 {e['top3']} ex-top5 {e['ex_top5']}")
