"""AI go/no-go in shadow for the M126_10 paper trial. Rules: strategies/AI_SHADOW_RULES.md. Reads the trial, never changes it.
  python -m src.research.ai_shadow todo                                          signals still to be rated, with the facts the AI may use
  python -m src.research.ai_shadow log 2026-12-23 1 SYMBOL go|no-go 55 "reason"   write one rating (once, before 09:15 of the next session)
  python -m src.research.ai_shadow score                                         outcomes of finished ratings, missed signals, verdict when due"""
import csv, datetime as dt, glob, os, sys
from collections import defaultdict
import numpy as np
from src.core.clock import ist_now
from src.research import run_s14 as R

DIR, DEC, PANEL = "state/ai_shadow", "state/paper_m126/decisions.csv", "data/raw/daily_panel_paper.npz"
COLS = ["signal_day", "sleeve", "symbol", "rank", "call", "confidence", "reason", "logged_at"]; SLIP, STOP, RISK, SLOT, HOLD = .001, .10, 500.0, 25_000 / 3, 21


def table(f): return list(csv.DictReader(open(f))) if os.path.exists(f) else []
def ratings(d=None): return table(f"{d or DIR}/ratings.csv")
def signals(dec=None): return [(r["made_on"], r["sleeve"], r["candidates_in_order"].split()) for r in table(dec or DEC) if r["action"] in ("BUY", "SWITCH")]


def deadline(day):
    """09:15 IST of the next weekday. (If that is a holiday the real open is later, so this is never too generous.)"""
    x = dt.date.fromisoformat(day) + dt.timedelta(1)
    while x.weekday() > 4: x += dt.timedelta(1)
    return f"{x}T09:15:00"


def log(day, sleeve, sym, call, conf, why, d=None, dec=None, now=None):
    d = d or DIR; now = now or ist_now().isoformat(timespec="seconds"); c = next((c for a, s, c in signals(dec) if (a, s) == (day, sleeve)), None)
    if c is None or sym not in c: raise SystemExit(f"REFUSED: {sym} is not a candidate of a signal on {day}, sleeve {sleeve}")
    if now[:19] >= deadline(day): raise SystemExit(f"REFUSED: too late, the deadline was {deadline(day)}")
    if call not in ("go", "no-go") or not 1 <= int(conf) <= 99 or not why.strip(): raise SystemExit("REFUSED: go or no-go, confidence 1 to 99 and a reason are needed")
    if any((r["signal_day"], r["sleeve"], r["symbol"]) == (day, sleeve, sym) for r in ratings(d)): raise SystemExit("REFUSED: already rated; a rating is never changed")
    os.makedirs(d, exist_ok=True); f = f"{d}/ratings.csv"; new = not os.path.exists(f)
    with open(f, "a", newline="") as h: w = csv.writer(h); new and w.writerow(COLS); w.writerow([day, sleeve, sym, c.index(sym) + 1, call, int(conf), " ".join(why.split())[:300], now])


def outcome(P, day, sym):
    """Net Rs and % of one rated name, or a word: 'open', 'not bought'."""
    if day not in P.D or P.D[-1] == day: return "open"
    t0 = P.D.index(day) + 1; J = np.flatnonzero(P.S == sym)
    if not len(J): return "not bought"
    j = J[0]; o, pc = P.O[t0, j], P.C[t0 - 1, j]
    if np.isnan(o) or P.other[t0, j] or P.H[t0, j] == P.L[t0, j] and o > pc: return "not bought"
    cf = P.cf[t0, j]; e = o / cf * (1 + SLIP); q = int(min(SLOT // e, RISK // (e * STOP)))
    if q < 1: return "not bought"
    stop, div, last, px = e * (1 - STOP) * cf, 0.0, o, None
    for t in range(t0, len(P.D)):
        if t > t0: div += q * np.nan_to_num(P.DV[t, j]) / cf
        if np.isnan(P.O[t, j]):
            if t - t0 >= HOLD + 5: px = last; break
            continue
        if t > t0 and (P.O[t, j] <= stop or t - t0 >= HOLD): px = P.O[t, j]; break
        last = P.C[t, j]
        if P.L[t, j] <= stop: px = stop; break
        if t + 1 < len(P.D) and P.other[t + 1, j]: px = last; break
    if px is None: return "open"
    b, x = q * e, q * px * (1 - SLIP) / cf; net = x - b + div - R.cost(b, x); return round(net, 2), round(100 * net / b, 3)


def verdict(S):
    """S = scored ratings with call, confidence, net_pct, signal. The rule sheet's four conditions."""
    g = defaultdict(lambda: ([], [])); [g[s["signal"]][s["call"] == "no-go"].append(s["pct"]) for s in S]; go, no = ([s["pct"] for s in S if s["call"] == k] for k in ("go", "no-go"))
    D = np.array([np.mean(a) - np.mean(b) for a, b in g.values() if a and b]); t = D.mean() / D.std(ddof=1) * len(D) ** .5 if len(D) > 2 and D.std(ddof=1) > 0 else 0.0
    w = np.array([s["pct"] > 0 for s in S], float); p = np.array([s["conf"] / 100 for s in S]); ok = dict(a_sizes=min(len(go), len(no)) >= 15, b_go_better=bool(go and no and np.mean(go) > np.mean(no) and t >= 2), c_nogo_lost=bool(no and np.mean(no) < 0), d_confidence=bool(((p - w) ** 2).mean() < ((w.mean() - w) ** 2).mean()))
    return dict(names=len(S), signals=len(g), due=len(S) >= 60 and len(g) >= 12, go=len(go), nogo=len(no), go_avg=round(float(np.mean(go)), 2) if go else None, nogo_avg=round(float(np.mean(no)), 2) if no else None, t=round(float(t), 2), checks=ok, result="FILTERS LOSERS" if all(ok.values()) else "DOES NOT FILTER LOSERS")


def score(P, d=None, dec=None, now=None):
    d = d or DIR; now = now or ist_now().isoformat(timespec="seconds"); rt = ratings(d); have = {(r["signal_day"], r["sleeve"], r["symbol"]) for r in rt}; f = f"{d}/scores.csv"; old = {(r["signal_day"], r["sleeve"], r["symbol"]): r for r in table(f)}; add, say = [], []
    for r in rt:
        k = (r["signal_day"], r["sleeve"], r["symbol"])
        if k in old: continue
        o = outcome(P, r["signal_day"], r["symbol"])
        if o != "open": add.append([*k, r["call"], r["confidence"], *(("", "") if o == "not bought" else o), "not bought" if o == "not bought" else "scored", now])
    if add:
        new = not os.path.exists(f)
        with open(f, "a", newline="") as h: w = csv.writer(h); new and w.writerow(["signal_day", "sleeve", "symbol", "call", "confidence", "net_rs", "net_pct", "status", "logged_at"]); w.writerows(add)
    miss = [(a, s, y) for a, s, c in signals(dec) for y in c if (a, s, y) not in have and now[:19] >= deadline(a)]
    if miss: say.append(f"MISSED: {len(miss)} candidates were never rated in time: {miss[-6:]}")
    S = [dict(signal=(r["signal_day"], r["sleeve"]), call=r["call"], conf=float(r["confidence"]), pct=float(r["net_pct"])) for r in table(f) if r["status"] == "scored"]; vf = f"{d}/verdict.txt"
    say.append(f"AI shadow: {len(rt)} names rated, {len(S)} scored from {len({s['signal'] for s in S})} signals (verdict at 60 names and 12 signals)")
    if os.path.exists(vf): say.append(open(vf).read().strip())
    elif S and (v := verdict(S))["due"]: open(vf, "w").write(f"AI SHADOW VERDICT {now[:10]}: {v}\n"); say.append(f"AI SHADOW VERDICT: {v}")
    return say


def todo(P):
    have = {(r["signal_day"], r["sleeve"], r["symbol"]) for r in ratings()}; now = ist_now().isoformat(timespec="seconds"); n = 0
    for day, s, c in signals():
        if now[:19] >= deadline(day) or day not in P.D: continue
        t = P.D.index(day); from src.research import daily_panel as d; R_ = d.renames()
        news = [(d.canon(p[0].split()[-1], day, R_), " : ".join(x.strip() for x in p[1:])) for f in sorted(glob.glob(f"data/raw/nse_pr/bm/{day}.txt")) for l in open(f, errors="replace") if len(p := l.split(" : ")) >= 3]
        for i, y in enumerate(c):
            if (day, s, y) in have: continue
            j = int(np.flatnonzero(P.S == y)[0]); C = P.C[:t + 1, j]; hi = np.nanmax(C[-252:]); r = np.diff(np.log(C[-61:])); n += 1
            print(f"{day} sleeve {s} #{i + 1} {y}: close {P.raw[t, j]:,.2f}; ranked return {P.mom[126][t, j]:+.0%}; last 5 sessions {P.r5[t, j]:+.1%}; last 21 {C[-1] / C[-22] - 1:+.1%}; daily swing {np.nanstd(r):.1%}; from 1-year high {C[-1] / hi - 1:+.1%}; above 200-day average {C[-1] / P.ma200[t, j] - 1:+.0%}; traded a day Rs {P.med[t, j] / 1e7:,.0f} cr")
            [print("     board meeting", x[:200]) for q, x in news if q == y]
    print(f"{n} names to rate" if n else "nothing to rate")


def main(a):
    if a[:1] == ["log"] and len(a) == 7: log(*a[1:]); print("written"); return
    if a[:1] in (["todo"], ["score"]): P = R.Panel(np.load(PANEL)); return todo(P) if a[0] == "todo" else print("\n".join(score(P)))
    print(__doc__)


if __name__ == "__main__": main(sys.argv[1:])
