"""Diagnosis of the options spreads (S1, S2, S5, S7) and stock futures (S3). End-of-day data, so a stop is checked once a day."""
import yaml, sys
import numpy as np
from src.backtest import eod_spread as es, multi_spread as ms
from src.backtest.run_eod_spread import load
from src.core.costs import charges
from src.core.windows import partition
from src.research import xs_futures as xf, run_xs, run_vrp_gate as g5
from src.analytics import compare_multi as cm
from src.research.diag_common import *
RT = yaml.safe_load(open("config/costs.yaml")); K = ("brokerage", "stt", "exchange", "sebi", "stamp", "gst")
def add(*c): return {k: sum(x[k] for x in c) for k in K}


def nifty(data, t, other=None):
    lot, c = t["lot"], es._chain(data[t["entry"]], t["entry"], t["expiry"]); a, b = c[t["short"]]["ClsPric"], c[t["long"]]["ClsPric"]; P = [charges("sell", "option", a * .95, lot, RT), charges("buy", "option", b * 1.05, lot, RT)]
    if t["reason"] == "expiry": iv = max(t["short"] - t["settle"], 0) - max(t["long"] - t["settle"], 0); g0 = (a - b - iv) * lot; extra = max(t["long"] - t["settle"], 0) * lot * RT["stt_options_sell_pct"] / 100; p = add(*P); p["stt"] += extra
    else: x = es._chain(data[t["exit"]], t["exit"], t["expiry"]); s, l = x[t["short"]]["ClsPric"], x[t["long"]]["ClsPric"]; g0 = (a - b - s + l) * lot; p = add(*P, charges("buy", "option", s * 1.05, lot, RT), charges("sell", "option", l * .95, lot, RT))
    o = dict(gross0=g0, slip=g0 - t["gross"], parts=p, net=t["net"], notional=t["max_loss"], stopped=t["reason"] != "expiry", date=t["entry"], sym="NIFTY", side=1)
    if o["stopped"]: o.update(cf_net=other["net"], back=other["net"] > 0, hit=None)
    return o


def part_nifty():
    O = []; data = load(); gate = g5.gate_map()
    for w, lo, hi, in (("is", "2024-11-21", "2025-12-31"), ("oos", "2026-01-01", "2026-12-18")):
        go = lambda **k: partition(es.run(data, .02, 100, .05, RT, entry_start=lo, entry_end=hi, **k)[0], "2025-12-31", "2026-12-18")[w]
        lab = "to Dec 2025" if w == "is" else "2026"; base = go(); by = {t["entry"]: t for t in base}; O.append(block(f"NIFTY put spread {lab}", [nifty(data, t) for t in base])); O.append(block(f"  with VIX filter {lab}", [nifty(data, t) for t in go(entry_gate=gate)]))
        if w == "is": O.append(block(f"  with 3x-credit stop {lab}", [nifty(data, t, by[t["entry"]]) for t in go(mtm_stop_mult=3.0)]))      # its 2026 window was never opened
    return O


def part_all(w):
    O = []; real = ms.close_trade
    for w in (w,):
        days, book = ms.load_all(*cm.W[w]["load"])
        def wrap(cd, lots, mll, days, di, book, rates, p, fails):
            t = real(cd, lots, mll, days, di, book, rates, p, fails)
            if t is None: return None
            q0 = dict(cd); b = book[(days[di], cd["sym"])]; i, j = (ms._find(b, cd["exp"], cd[k], cd["call"]) for k in ("Ks", "Kl")); q0["credit"] = b["cls"][i] - b["cls"][j]; z = lambda pp, c: real(c, lots, mll, days, di, book, rates, pp, dict(data_failure_no_exit_marks=0))
            t["g0"] = z({**p, "slip": 0.0, "stop_frac": None, "hold": t["exit_i"] - di}, q0)["gross"]
            if t["reason"] == "stop": t["cf"] = z({**p, "stop_frac": None}, cd)["net"]
            b = book[(days[t["exit_i"]], cd["sym"])]; i, j = (ms._find(b, cd["exp"], cd[k], cd["call"]) for k in ("Ks", "Kl")); q = int(cd["lot"] * lots); s = p["slip"]; bs, sl = ms._mark(b, i) * (1 + s), ms._mark(b, j) * (1 - s)
            t["parts"] = add(charges("sell", "option", cd["s_px"], q, rates), charges("buy", "option", cd["l_px"], q, rates), charges("buy", "option", bs, q, rates), charges("sell", "option", sl, q, rates)); assert abs(sum(t["parts"].values()) - t["charges"]) < .01
            return t
        ms.close_trade = wrap
        def conv(T): return [dict(gross0=t["g0"], slip=t["g0"] - t["gross"], parts=t["parts"], net=t["net"], notional=t["max_loss"], stopped=t["reason"] == "stop", date=t["entry"], **(dict(cf_net=t["cf"], back=t["cf"] > 0, hit=None) if t["reason"] == "stop" else {})) for t in T]
        for lab, k in (("All-stock option spreads", {}),) + ((("  with 60% stop", dict(stop_frac=.6)),) if w == "is" else ()):
            T, _ = ms.simulate(days, book, RT, *cm.W[w]["entry"], **k); O.append(block(f"{lab} {'to Dec 2025' if w == 'is' else '2026'}", conv(T)))
        ms.close_trade = real; del book, days
    return O


def part_fut(w):
    O = []; leg0 = xf.leg
    for w in (w,):
        P = xf.Panel(xf.load_fut(*run_xs.LOAD[w])); sg = xf.signals(P); U = xf.universe(P, run_xs.N); i0, i1 = run_xs.idx(P, run_xs.DEC[w][0]), run_xs.idx(P, run_xs.DEC[w][1], first=False); T = []; per = []
        def leg(P, sym, side, e, x, rates, slip, jump=.12):
            r = leg0(P, sym, side, e, x, rates, slip, jump)
            if r is None: return None
            E = [k for k in P.contracts[(P.days[e], sym)] if k - P.dayord[P.days[x]] >= 3][0]; a, b = P.cls[(P.days[e], sym, E)], P.cls[(P.days[x], sym, E)]; lot = int(P.lot[(P.days[e], sym)]); s = slip / 1e4; fa, fb = a * (1 + side * s), b * (1 - side * s); u, v = ("buy", "sell") if side > 0 else ("sell", "buy")
            p = add(charges(u, "future", fa, lot, rates), charges(v, "future", fb, lot, rates)); g = side * (b - a) * lot; sl = side * ((fa - a) + (b - fb)) * lot; T.append(dict(gross0=g, slip=sl, parts=p, net=g - sl - sum(p.values()), notional=a * lot, stopped=False, date=P.days[e])); return r
        xf.leg = leg
        for n, s in sg.items(): T.clear(); xf.run_signal(P, s, U, xf.HOLD[n], run_xs.Q, 1, RT, run_xs.SLIP, i0, i1, 0); O.append(block(f"Futures {n.split(' ')[0]} {'2025' if w == 'is' else '2026'}", list(T)))
        xf.leg = leg0; del P
    return O


if __name__ == "__main__":
    a = sys.argv[1:]; print("\n==", *a, "(option bp are of the maximum loss; futures are one lot per leg)"); report(part_nifty() if a[0] == "nifty" else {"all": part_all, "fut": part_fut}[a[0]](a[1]))
