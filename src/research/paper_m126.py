"""Forward PAPER trial of the frozen momentum rules (strategies/M126_10_RULES.md). No broker, no orders, no money.
  python -m src.research.paper_m126 start YYYY-MM-DD   once, after the human's go-ahead: the first decision day, which must not have closed yet
  python -m src.research.paper_m126 evening            every evening after the NSE bulletin is out
  python -m src.research.paper_m126 check              the frozen files are unchanged
Each evening the frozen engine is replayed from the first decision day. Rows already written may never change: any difference is reported and nothing is written."""
import csv, datetime as dt, glob, hashlib, json, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from src.core.clock import ist_now
from src.data import watchlists
from src.research import run_s14 as R, run_s16 as W, watch

DIR, LOCK, PANEL, FROM = "state/paper_m126", "strategies/M126_10_RULES.lock", "data/raw/daily_panel_paper.npz", "2025-01-01"
FROZEN = ("strategies/M126_10_RULES.md", "src/research/run_s16.py", "src/research/run_s14.py", "src/research/watch.py")
CAP, KILL, LIMIT = 50_000.0, 0.25, 0.08
BAR_SESSIONS, BAR_TRADES, FUND = 126, 30, 15_000.0
COLS = {"decisions": ["made_on", "sleeve", "action", "candidates_in_order", "logged_at"], "fills": ["date", "sleeve", "side", "symbol", "qty", "price", "why", "net", "logged_at"], "equity": ["date", "value", "peak", "drop_rs", "drop_pct", "nifty_fund_15000", "open_positions", "logged_at"]}


def digest(): return {f: hashlib.sha256(open(f, "rb").read()).hexdigest() for f in FROZEN}
def intact(): return os.path.exists(LOCK) and json.load(open(LOCK)) == digest()


def setup():
    """The frozen numbers, set here so that no other script's settings can leak in."""
    R.SLOTS, R.SLOT, R.RISK, R.SLIP, R.CAP, W.OFF, W.CYC = 3, 25_000 / 3, 500.0, 0.001, CAP, 7, 21


def locks(P):
    """(cannot sell, cannot buy): one-price days, or a close on a 2/5/10/20% circuit band."""
    pc = np.vstack([np.full((1, P.C.shape[1]), np.nan), P.C[:-1]])
    with np.errstate(all="ignore"):
        r, one, band = P.C / pc - 1, P.H == P.L, np.zeros(P.C.shape, bool)
        for b in (.02, .05, .10, .20): band |= np.abs(np.abs(r) - b) < .0035
        return (one & (r < 0)) | (band & (r < 0) & (P.C <= P.L * 1.0005)), (one & (r > 0)) | (band & (r > 0) & (P.O >= P.H * .9995))


def book(P, first, stopped=None):
    """Everything the rules imply from the first decision day to the last day of the panel. stopped = the evening the trial was ended: all positions go at the next open that trades."""
    setup(); lk = locks(P); T = [t for t, d in enumerate(P.D) if d >= first]; T1 = [t for t in T if not stopped or P.D[t] <= stopped]
    if not T1: return dict(decisions=[], fills=[], equity=[], pos={}, plan={}, days=[])
    snap = {}; out, eq = W.run(P, "M126", .10, T1, 0, lock=lk, snap=snap); pos, plan, eq = snap["pos"], snap["plan"], list(eq); cash = CAP + sum(r["net"] for r in out)
    for t in T[len(T1):]:
        for s, p in list(pos.items()):
            j = p["j"]; p["div"] += p["q"] * P.DV[t, j] / p["cf"]
            if np.isnan(P.O[t, j]):
                p["miss"] += 1
                if p["miss"] < 5: continue
                px, why = p["last"], "delisted"
            elif lk[0][t, j]: p["last"] = P.C[t, j]; p["miss"] = 0; continue
            else: px, why = P.O[t, j], "trial ended"
            b, x = p["q"] * p["e"], p["q"] * px * .999 / p["cf"]; c = R.cost(b, x); net = x - b + p["div"] - c; cash += net; del pos[s]
            out.append(dict(j=j, sym=str(P.S[j]), t0=p["t0"], t1=t, buy=b, net=net, why=why, px=px, slot=s, q=p["q"]))
        eq.append(cash + sum(p["q"] * (p["last"] / p["cf"] - p["e"]) + p["div"] for p in pos.values()))
    fills = [(P.D[r["t0"]], r["slot"] + 1, "BUY", str(P.S[r["j"]]), r["q"], r["buy"] / r["q"], "entry", "") for r in out] + [(P.D[p["t0"]], s + 1, "BUY", str(P.S[p["j"]]), p["q"], p["e"], "entry", "") for s, p in pos.items()]
    fills += [(P.D[r["t1"]], r["slot"] + 1, "SELL", str(P.S[r["j"]]), r["q"], r["px"] * .999 / P.cf[r["t0"], r["j"]], r["why"], round(r["net"], 2)) for r in out]
    pk = np.maximum.accumulate(np.r_[CAP, eq])[1:]; e = [(P.D[t], round(v, 2), round(m, 2), round(m - v, 2), round(100 * (m - v) / m, 2)) for t, v, m in zip(T, eq, pk)]
    return dict(fills=sorted(fills, key=lambda f: (f[0], f[2] == "BUY", f[1])), equity=e, pos=pos, plan={} if stopped else plan, days=[P.D[t] for t in T], drop=(pk - np.array(eq)) / pk)


def table(name, d=None):
    f = f"{d or DIR}/{name}.csv"; return list(csv.reader(open(f)))[1:] if os.path.exists(f) else []


def append(name, rows, d=None):
    f = f"{d or DIR}/{name}.csv"; new = not os.path.exists(f)
    with open(f, "a", newline="") as h: w = csv.writer(h); new and w.writerow(COLS[name]); w.writerows(rows)


def fund(days, first):
    """The bar: Rs 15,000 in NIFTYBEES (its price already carries the dividends and the fund's fees), bought at the open of the first session after the first decision day. {date: value}"""
    from src.data import nse_events as E
    out, q, last = {}, None, FUND
    for day in days:
        for r in csv.reader(open(f"{E.ROOT}/bc/{day}.txt", errors="replace")):
            if len(r) >= 10 and r[1].strip() == "NIFTYBEES" and E._iso(r[6]) == day and q: a = E.parse_purpose(r[9]); q *= a["factor"]; q *= 1 + (a["div"] or 0) / (last / q)
        x = next((r for r in csv.reader(open(f"{E.ROOT}/pd/{day}.txt", errors="replace")) if len(r) > 13 and r[2].strip() == "NIFTYBEES" and r[1].strip() == "EQ"), None)
        if x and day > first: q = q or FUND / float(x[5]); last = q * float(x[8])
        out[day] = last
    return out


def record(P, first, d=None, now=None, bar=None):
    """Compare the replay with the rows already written, then add today's rows. Returns the lines to report."""
    d = d or DIR; now = now or ist_now().isoformat(timespec="seconds"); sf = f"{d}/stopped.json"; stopped = json.load(open(sf))["evening"] if os.path.exists(sf) else None
    b = book(P, first, stopped); say = []
    if not b["days"]: return [f"NOT YET: first decision day is {first}; data ends {P.D[-1]}"]
    fmt = lambda f: [f[0], str(f[1]), f[2], f[3], str(f[4]), f"{round(f[5], 4) + 0.00001:.2f}", f[6], str(f[7])]; new = [fmt(f) for f in b["fills"]]; old = [r[:-1] for r in table("fills", d)]
    bar = bar or {}; eq = [[x[0]] + [str(v) for v in x[1:]] + [f"{bar.get(x[0], FUND):.2f}"] for x in b["equity"]]; oe = [r[:6] for r in table("equity", d)]
    if any(o not in new for o in old) or oe != eq[:len(oe)]:
        return ["MISMATCH: today's data gives a different past from the one already written. Nothing was written; find the cause first.", *[f"  written, not reproduced: {o}" for o in old if o not in new], *[f"  value differs: written {o} now {e}" for o, e in zip(oe, eq) if o != e][:5]]
    fresh = [f for f in new if f not in old]; dec = table("decisions", d); seen = {(r[0], r[1]) for r in dec}
    for f in fresh:
        due = [r for r in dec if r[1] == f[1] and r[0] < f[0] and f[3] in r[3].split()]
        if f[2] == "BUY" and not due: say.append(f"LATE: the choice of {f[3]} was not written down before {f[0]}")
        say.append(f"{f[2]} {f[4]} {f[3]} at {f[5]} on {f[0]} ({f[6]}{', net ' + f[7] if f[7] else ''})")
    append("fills", [f + [now] for f in fresh], d); append("equity", [e + [str(len(b["pos"])) if e is eq[-1] else "", now] for e in eq[len(oe):]], d); day = b["days"][-1]
    if stopped is None:
        hit = next((i for i, x in enumerate(b["drop"]) if x >= KILL), None)
        if hit is not None or os.path.exists("state/KILL_SWITCH"):
            json.dump(dict(evening=day, why="25% kill rule" if hit is not None else "manual kill switch", logged_at=now), open(sf, "w")); say.append("TRIAL ENDED: no new entries; every position is sold at the next open that trades"); b["plan"] = {}
        rows = [[day, str(s + 1), "SWITCH" if s in b["pos"] else "BUY", " ".join(str(P.S[j]) for j in c), now] for s, c in b["plan"].items() if (day, str(s + 1)) not in seen]
        append("decisions", rows, d); say += [f"DECISION for the next open, sleeve {r[1]}: {r[2]}, first choice that can be bought: {r[3]}" for r in rows]
    v = b["equity"][-1]; closed = sum(f[2] == "SELL" for f in new); out = sum(R.cost(p["q"] * p["e"], p["q"] * p["last"] / p["cf"]) + .001 * p["q"] * p["last"] / p["cf"] for p in b["pos"].values()); mine, nifty = v[1] - out - CAP, bar.get(day, FUND) - FUND; vf = f"{d}/verdict.json"
    say.append(f"BAR: strategy {mine:+,.0f} after all costs, Nifty fund with dividends {nifty:+,.0f} on Rs 15,000 (session {len(b['days']) - 1}, {closed} closed trades; judged at {BAR_SESSIONS} sessions and {BAR_TRADES} trades)")
    if bar and len(b["days"]) - 1 >= BAR_SESSIONS and closed >= BAR_TRADES and not os.path.exists(vf):
        json.dump(dict(evening=day, strategy=round(mine, 2), nifty_fund=round(nifty, 2), result="ABOVE THE BAR" if mine > nifty else "BELOW THE BAR: REJECTED", logged_at=now), open(vf, "w")); say.append(f"VERDICT: {'above the bar; real money is now a question for the human' if mine > nifty else 'below the bar; rejected'}"); say.append(luck_line(d))
    say.append(f"{v[0]}: value Rs {v[1]:,.0f}, drop from peak Rs {v[3]:,.0f} ({v[4]}%), {len(b['pos'])} open, {sum(f[2] == 'SELL' for f in new)} closed trades")
    if v[4] >= LIMIT * 100: say.append("NOTE: past the 8% limit set for real money. The trial goes on; real money would not.")
    return say


def luck_line(d):
    """Printed beside the verdict (backtests/TRIALS.md S24). It informs the human and changes nothing; a failure here must not stop the evening run."""
    try:
        from src.research import luck
        return luck.line(d)
    except Exception as e:
        return f"LUCK CHECK could not be computed ({type(e).__name__}); run python -m src.research.luck paper"


def announce(P, d=None):
    """Read the announced rights/demerger ex-dates: P.tomorrow marks the ones on the next weekday (the rules sell at the close before). Returns every announced one as {symbol: text}."""
    from src.data import nse_events as E
    d = d or P.D[-1]; x = dt.date.fromisoformat(d) + dt.timedelta(1); P.tomorrow = np.zeros(P.C.shape[1], bool); out = {}; ix = {str(s): j for j, s in enumerate(P.S)}
    while x.weekday() > 4: x += dt.timedelta(1)
    for r in csv.reader(open(f"{E.ROOT}/bc/{d}.txt", errors="replace")):
        e = E._iso(r[6]) if len(r) >= 10 else None
        if e and e > d and r[1].strip() in ix and r[0].strip() in ("EQ", "BE") and E.parse_purpose(r[9])["other"]:
            out[r[1].strip()] = f"{r[9].strip()}, ex-date {e}"; P.tomorrow[ix[r[1].strip()]] |= e == x.isoformat()
    return out


def refresh():
    """Missing bulletins (every calendar day, because special sessions fall on weekends), then the panel."""
    import runpy, urllib.request
    g = runpy.run_path("scripts/fetch_nse_pr.py"); [os.makedirs(f"data/raw/nse_pr/{k}", exist_ok=True) for k in ("bc", "bm", "pd")]
    a, today = dt.date.fromisoformat(FROM), ist_now().date(); days = [(a + dt.timedelta(i)).isoformat() for i in range((today - a).days + 1)]; days = [x for x in days if not os.path.exists(f"data/raw/nse_pr/pd/{x}.txt")]
    with ThreadPoolExecutor(6) as ex: got = dict(ex.map(g["get"], days))
    bad = [f"{x} {s}" for x, s in got.items() if not s.startswith(("OK", "MISSING 404")) or (s.startswith("MISSING") and dt.date.fromisoformat(x).weekday() < 5 and x > (today - dt.timedelta(7)).isoformat())]
    t = urllib.request.urlopen(urllib.request.Request("https://nsearchives.nseindia.com/content/equities/symbolchange.csv", headers=g["UA"]), timeout=30).read()
    if len(t) > 50_000: open("data/ref/nse_symbolchange.csv", "wb").write(t)
    os.environ.update(PANEL_OUT=PANEL, PANEL_FROM=FROM, PANEL_TO="9999")
    from src.research import daily_panel as d
    d.OUT, d.LO, d.HI = PANEL, FROM, "9999"; d.build()
    with ThreadPoolExecutor(6) as ex: list(ex.map(watchlists.fetch, [str(x) for x in np.load(PANEL)["dates"]]))
    return bad


def gaps(root="data/raw/nse_pr", since=FROM):
    """Sessions missing between the downloaded files, as (day before, day after). Each day's file states every stock's previous close, so it must match the file before it; this needs no holiday calendar."""
    last, day0, out = None, None, []
    for f in sorted(glob.glob(f"{root}/pd/*.txt")):
        day = os.path.basename(f)[:10]
        if day < since: continue
        now = {r[2].strip(): (r[4].strip(), r[8].strip()) for r in csv.reader(open(f, errors="replace")) if len(r) > 8 and r[1].strip() == "EQ"}
        if last is not None:
            both = [s for s in now if s in last and now[s][0] and last[s][1]]
            if sum(abs(float(now[s][0]) - float(last[s][1])) < .005 for s in both) < .9 * max(len(both), 1): out.append((day0, day))
        last, day0 = now, day
    return out


def listed(day):
    f = f"{watchlists.OUT}/{day}.csv"
    if not os.path.exists(f): return False
    r = list(csv.reader(open(f))); return any(x[1] == "20" for x in r) and any(x[3] == "100" for x in r)


def main(a):
    if a[:1] == ["check"] or not intact(): ok = intact(); print("rules unchanged" if ok else "STOP: a frozen file differs from the lock; nothing was run"); return 0 if ok else 2
    sf = f"{DIR}/start.json"
    if a[:1] == ["start"]:
        now = ist_now(); day = dt.date.fromisoformat(a[1])
        if os.path.exists(sf): print("already started:", open(sf).read()); return 2
        if (day, 15) < (now.date(), now.hour): print("the first decision day must not have closed yet"); return 2
        os.makedirs(DIR, exist_ok=True); json.dump(dict(first_decision_day=a[1], logged_at=now.isoformat(timespec="seconds"), rules=digest()), open(sf, "w"), indent=1); print("trial starts with the close of", a[1]); return 0
    if a[:1] != ["evening"]: print(__doc__); return 2
    if not os.path.exists(sf): print("NOT STARTED: waiting for the human's go-ahead"); return 0
    bad = refresh(); holes = gaps()
    if holes: print("STOP: a trading session is missing from NSE's files (between " + ", ".join(f"{a} and {b}" for a, b in holes) + "); nothing was decided or written. Run again later."); return 1
    P = R.Panel(np.load(PANEL))
    if not listed(P.D[-1]): print(f"STOP: NSE's ASM/GSM and band lists for {P.D[-1]} are not available; nothing was decided or written. Run again later."); return 1
    P.U &= ~watch.blocked(P); first = json.load(open(sf))["first_decision_day"]; ann = announce(P); say = record(P, first, bar=fund([x for x in P.D if x >= first], first)); print("\n".join(say))
    if say[0][:3] not in ("NOT", "MIS"):
        for p in book(P, first)["pos"].values():
            if str(P.S[p["j"]]) in ann: print(f"NOTICE: {P.S[p['j']]} {ann[str(P.S[p['j']])]}: sold at the close of the session before")
    if bad: print("no bulletin (holiday, not out yet, or a download problem):", bad)
    return 1 if say[0].startswith("MISMATCH") else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
