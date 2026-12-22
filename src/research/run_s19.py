"""S19: gap fade, only on big gaps in volatile stocks with a volume surge. Rules and pass rule in backtests/TRIALS.md (S19), written before any run.
  python -m src.research.run_s19 seal      # copy the minute data that ends before the locked window; every other command but `open` reads only that copy
  python -m src.research.run_s19 build     # all versions on the older years; prints which one (if any) may open the box
  python -m src.research.run_s19 open      # ONE run of the frozen version on the locked window; refuses without strategies/S19_FROZEN.json in git, and refuses a second time"""
import bisect, csv, glob, hashlib, itertools, json, os, subprocess, sys
from collections import defaultdict
import numpy as np
from src.backtest import intraday_alt as ia, orb, orb_portfolio
from src.backtest.metrics import summary
from src.research import daily_panel as dp, panel
from src.research.run_orb import RATES, CAPITAL, RISK, rates_x
FULL, OLD = "data/raw/cache", "data/raw/cache_old"
LOCK_FROM, LOCK_TO, START = "2025-06-19", "2026-12-18", "2021-01-01"
BOX, FROZEN, OPENED = "strategies/S19_LOCKBOX.json", "strategies/S19_FROZEN.json", "backtests/results/s19_locked_test.txt"
MIN_ORDER, MIN_TRADES = 15_000.0, 100
GRID = {f"G{g}_R{int(r * 100)}_V{v}": (g / 100, r, v) for g, r, v in itertools.product((2, 3, 4), (.5, .75), (2, 4))}
REFS = {**{f"G{g}_plain": (g / 100, 0, 0) for g in (2, 3, 4)}, **{f"G{g}_range50_only": (g / 100, .5, 0) for g in (2, 3, 4)}, **{f"G{g}_vol2_only": (g / 100, 0, 2) for g in (2, 3, 4)}}


def seal():
    os.makedirs(OLD, exist_ok=True); h = hashlib.sha256(); n = 0
    for f in sorted(glob.glob(f"{FULL}/*.npz")):
        z = np.load(f); a, b = z["dates"] < LOCK_FROM, z["all_dates"] < LOCK_FROM; n += int((~a).sum()); h.update(z["px"][~a].tobytes())
        np.savez(f"{OLD}/{os.path.basename(f)}", **{k: z[k][b if k.startswith("all_") else a] for k in z.files})
    json.dump(dict(locked_from=LOCK_FROM, locked_to=LOCK_TO, stocks=len(glob.glob(f"{OLD}/*.npz")), locked_stock_days=n, sha256_of_locked_prices=h.hexdigest()), open(BOX, "w"), indent=1); print(open(BOX).read())


def kept_out(days):
    """{day: symbols NSE listed in GSM/ASM or on a 2/5/10% band} by the latest list dated BEFORE that day, i.e. known before the open."""
    rn = dp.renames(); have = sorted(os.path.basename(f)[:10] for f in glob.glob("data/raw/watch/*.csv")); out = {}
    for d in days:
        i = bisect.bisect_left(have, d) - 1
        out[d] = {dp.canon(r[0], have[i], rn) for r in csv.reader(open(f"data/raw/watch/{have[i]}.csv")) if r[1] in ("2", "5", "10") or any(x not in ("", "100", "-", "NA") for x in r[2:5])} if i >= 0 else set()
    return out


def candidates(root, lo, hi, cut=.02):
    panel.ROOT = root; syms = sorted(os.path.basename(f)[:-4] for f in glob.glob(f"{root}/*.npz")); P = panel.build(syms)
    P = P[(P.date >= lo) & (P.date <= hi)].copy(); P["rk"] = P.atr.groupby(P.date).rank(pct=True)
    C = P[P.gap.abs().ge(cut) & P.atr.gt(0) & P.rvol5.notna()]; bad = kept_out(sorted(C.date.unique())); n = len(C)
    C = C[[r.sym not in bad[r.date] for r in C.itertuples()]]; print(f"{root}: {len(syms)} stocks, {P.date.nunique()} days {P.date.min()}..{P.date.max()}, gaps >= {cut:.0%}: {n}, kept out by NSE lists: {n - len(C)}"); return C


def plans(C, slip=orb.SLIP):
    out = []
    for s, g in C.groupby("sym"):
        px = np.load(f"{panel.ROOT}/{s}.npz")["px"]
        for r in g.itertuples():
            p, _ = ia.plan_gap_fade([tuple(x) for x in px[r.row]], r.prev_adj, .02, slip)
            if p: out.append((r.date, s, abs(r.gap), r.rk, r.rvol5, p))
    return out


def trades(L, v, rates=RATES):
    G, rk, rv = v; day = defaultdict(list); T = []
    for d, s, g, k, x, p in L:
        if g >= G and k > rk and x >= rv: day[d].append((s, p))
    for d in sorted(day): T += [dict(date=d, **t) for t in orb_portfolio.run_day(day[d], CAPITAL, RISK, rates, min_order=MIN_ORDER)[0]]
    return T


def flip(T, draws=20000):
    """Report only: how often random signs on the same gross results do as well (is the gross profit more than luck?)."""
    g = np.array([t["gross"] for t in T]); r = np.random.default_rng(19).choice([-1, 1], (draws, len(g))) @ g; return float((r >= g.sum()).mean())


def stat(T, L=None, v=None):
    if not T: return dict(n=0, net=0.0, x21=0.0, text="no trades")
    s = summary([t["net"] for t in T], CAPITAL); no = sum(t["notional"] for t in T); y = defaultdict(float)
    for t in T: y[t["date"][:4]] += t["net"]
    raw = sum(t["gross"] for t in T); net = s["net_pnl"]; x21 = net - y.get("2021", 0)
    return dict(n=len(T), net=net, x21=x21, text=f"n={len(T):4d} before charges {raw:8.0f} ({raw / no * 1e4:5.1f}bp) charges {sum(t['costs'] for t in T):7.0f} ({sum(t['costs'] for t in T) / no * 1e4:4.1f}bp) NET {net:8.0f} PF {s['profit_factor'] or 0:.2f} win {s['win_rate']:.0%} DD {s['max_dd_pct']:4.1f}% | without 2021 {x21:7.0f} | " + " ".join(f"{k}:{x:.0f}" for k, x in sorted(y.items())))


def detail(L, C, v):
    T = trades(L, v); w = defaultdict(float)
    for t in T: w[t["symbol"]] += t["net"]
    print("  top stocks:", [(k, round(x)) for k, x in sorted(w.items(), key=lambda k: -k[1])[:4]], "| worst:", [(k, round(x)) for k, x in sorted(w.items(), key=lambda k: k[1])[:3]], "| without 5 best trades:", round(sum(sorted(t["net"] for t in T)[:-5])))
    print("  short / long:", [round(sum(t["net"] for t in T if t["side"] == s)) for s in (-1, 1)], "| exits:", {r: sum(t["reason"] == r for t in T) for r in ("target", "stop", "gap_stop", "time")}, "| worst trade:", round(min(t["net"] for t in T)), f"| random-sign p {flip(T):.3f}")
    print("  charges doubled:", stat(trades(L, v, rates_x(2)))["text"][:110]); print("  slippage 0.10%: ", stat(trades(plans(C, .001), v))["text"][:110])


def build():
    C = candidates(OLD, START, "2025-06-18"); assert C.date.max() < LOCK_FROM; L = plans(C); R = {}
    for lab, V in (("THE 12 VERSIONS", GRID), ("REFERENCE ONLY (filters off; cannot be chosen)", REFS)):
        print(f"\n{lab}")
        for n, v in V.items(): R[n] = stat(trades(L, v)); print(f"{n:18s} {R[n]['text']}")
    ok = [n for n in GRID if R[n]["n"] >= MIN_TRADES and R[n]["net"] > 0 and R[n]["x21"] > 0]; best = max(ok or GRID, key=lambda n: R[n]["net"])
    print(f"\nMAY OPEN THE BOX: {ok or 'NONE'}"); print("CHOSEN" if ok else "best by net, for information only (may not open the box)", best); detail(L, C, GRID[best])
    if ok: json.dump(dict(version=best, gap=GRID[best][0], range_rank=GRID[best][1], volume=GRID[best][2]), open(FROZEN, "w"), indent=1)


def open_box():
    if os.path.exists(OPENED): sys.exit("The box has been opened once. It stays closed.")
    if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", FROZEN, "src/research/run_s19.py"]).returncode or subprocess.run(["git", "ls-files", "--error-unmatch", FROZEN], capture_output=True).returncode: sys.exit("Commit the frozen version first.")
    v = GRID[json.load(open(FROZEN))["version"]]; C = candidates(FULL, LOCK_FROM, LOCK_TO); L = plans(C); r = stat(trades(L, v)); t = f"LOCKED WINDOW {LOCK_FROM}..{LOCK_TO} {json.load(open(FROZEN))['version']}\n{r['text']}\n{'PASS' if r['net'] > 0 else 'FAIL: DROPPED'}"
    open(OPENED, "w").write(t + "\n"); print(t); detail(L, C, v)


if __name__ == "__main__": dict(seal=seal, build=build, open=open_box)[sys.argv[1]]()
