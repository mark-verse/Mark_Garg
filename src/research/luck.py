"""Is the lead over the fund more than luck? Definitions fixed in backtests/TRIALS.md S24 before any number. Changes no trade and not the trial's bar.
  python -m src.research.luck backtest    the locked M126_10, 21 start days, 2011-2021 and 2022-2026
  python -m src.research.luck paper       the closed trades of the paper trial"""
import copy, csv, sys
from multiprocessing import Pool
import numpy as np
from src.research import paper_m126 as F, run_s14 as R, run_s16 as W, watch

AT_OPEN, FUND = ("rule", "gap_stop", "trial ended"), 15_000.0


def stats(x):
    x = np.array(x, float); n = len(x); m = x.mean(); sd = x.std(ddof=1) if n > 1 else 0.0; se = sd / n ** .5 if n > 1 else 0.0
    return dict(n=n, mean=float(m), median=float(np.median(x)), without_best3=float(np.sort(x)[:-3].mean()) if n > 3 else float("nan"), t=float(m / se) if se else 0.0, needed=float((2 * sd / m) ** 2) if m > 0 else None)


def more_than_luck(s): return bool(s["mean"] > 0 and s["median"] > 0 and s["without_best3"] > 0 and s["t"] >= 2)


def monthly(D, eq, px):
    """Strategy profit minus the profit of Rs 15,000 bought once in the fund, month by month (Rs)."""
    last = {d[:7]: i for i, d in enumerate(D)}; prev, out = 0, []
    for m in sorted(last):
        i = last[m]; out.append((eq[i] - eq[prev]) - FUND / px[0] * (px[i] - px[prev])); prev = i
    return out


def dhan_cost(buy, sell):
    """Dhan delivery (dhan.co/pricing, read 2026-12-30): no brokerage, Rs 12.50 + GST per sale; taxes and exchange fees as everywhere."""
    t = buy + sell; x = .000030699 * t + t * 10 / 1e7; return 1.18 * x + 1.18 * 12.5 + .001 * t + .00015 * buy


def bulletin_prices(days):
    """NIFTYBEES (open, close) per day from the bulletins, splits and dividends put back in."""
    from src.data import nse_events as E
    q, last, out = 1.0, None, {}
    for d in days:
        for r in csv.reader(open(f"{E.ROOT}/bc/{d}.txt", errors="replace")):
            if len(r) >= 10 and r[1].strip() == "NIFTYBEES" and E._iso(r[6]) == d and last: a = E.parse_purpose(r[9]); q *= a["factor"]; q *= 1 + (a["div"] or 0) / (last / q)
        x = next(r for r in csv.reader(open(f"{E.ROOT}/pd/{d}.txt", errors="replace")) if len(r) > 13 and r[2].strip() == "NIFTYBEES" and r[1].strip() == "EQ")
        out[d] = (q * float(x[5]), q * float(x[8])); last = out[d][1]
    return out


def excess(net, buy, a, b, why, price): return net / buy - (price(b)[0 if why in AT_OPEN else 1] / price(a)[0] - 1)


def closed(d=None, price=None):
    """Excess of every closed paper trade: BUY and SELL rows of one sleeve belong together."""
    rows = F.table("fills", d); held, out = {}, []
    if price is None and rows:
        import glob, os
        days = [os.path.basename(f)[:10] for f in sorted(glob.glob("data/raw/nse_pr/pd/*.txt"))]; P = bulletin_prices([x for x in days if x >= min(r[0] for r in rows)]); price = P.__getitem__
    for r in sorted(rows, key=lambda r: (r[0], r[2] == "BUY")):
        if r[2] == "BUY": held[r[1]] = (r[0], int(r[4]) * float(r[5]))
        else: a, buy = held.pop(r[1]); out.append(excess(float(r[7]), buy, a, r[0], r[6], price))
    return out


def line(d=None, price=None):
    x = closed(d, price)
    if len(x) < 4: return f"LUCK CHECK: {len(x)} closed trade{'' if len(x) == 1 else 's'}: too few to say anything"
    s = stats(x); return f"LUCK CHECK ({s['n']} closed trades against the fund over the same days): average {s['mean']:+.2%}, middle {s['median']:+.2%}, without best 3 {s['without_best3']:+.2%}, {s['t']:.1f} standard errors -> {'more than luck' if more_than_luck(s) else 'NOT shown to be more than luck'}"


def job(k):
    r, eq = W.run(P, "M126", .10, T, k, lock=LK); price = lambda d: PX[d]; x, lost, save = [], [], 0.0; D = [P.D[t] for t in T]
    for q in r:
        a, b = P.D[q["t0"]], P.D[q["t1"]]; x.append(excess(q["net"], q["buy"], a, b, q["why"], price)); sell = q["q"] * q["px"] * (1 - R.SLIP) / P.cf[q["t0"], q["j"]]; save += R.cost(q["buy"], sell) - dhan_cost(q["buy"], sell)
        lost.append(-1 - (price(b)[1] / price(a)[0] - 1) if q["why"] == "delisted" else x[-1])
    years = (np.datetime64(D[-1]) - np.datetime64(D[0])).astype(int) / 365.25
    return dict(s=stats(x), pass_=more_than_luck(stats(x)), m=stats(monthly(D, eq, [PX[d][1] for d in D])), delisted=sum(q["why"] == "delisted" for q in r), lost=float(np.mean(lost)), save=save / years, per_year=len(r) / years)


def backtest():
    global P, T, LK, PX
    from src.research import run_s23 as S
    d, o, c = S.series("NIFTYBEES"); PX = dict(zip(d, zip(o, c)))
    for name in ("2011-2021", "2022-2026"):
        F.setup(); f, a, b, wl = S.WIN[name]; P = R.Panel(np.load(f)); LK = F.locks(P)
        if wl: P = copy.copy(P); P.U = P.U & ~watch.blocked(P)
        T = [t for t, day in enumerate(P.D) if a <= day <= b]
        with Pool(3) as p: X = p.map(job, range(21))
        g = lambda k: float(np.mean([x["s"][k] for x in X])); need = [x["s"]["needed"] for x in X if x["s"]["needed"]]
        print(f"{name}: per trade against the fund: {g('n'):.0f} trades a run ({np.mean([x['per_year'] for x in X]):.1f} a year), average {g('mean'):+.2%}, middle {g('median'):+.2%}, without best 3 {g('without_best3'):+.2%}, {g('t'):.2f} standard errors | runs that pass all four: {sum(x['pass_'] for x in X)}/21")
        print(f"  trades needed for 2 standard errors at that average and spread: {np.median(need):.0f} (middle of {len(need)} runs with an average above 0)" if need else "  no run has an average above 0")
        print(f"  month by month on the account: strategy minus fund Rs {np.mean([x['m']['mean'] for x in X]):+.0f} a month, {np.mean([x['m']['t'] for x in X]):.2f} standard errors | runs at 2 or more: {sum(x['m']['t'] >= 2 for x in X)}/21")
        print(f"  trades closed as delisted: {sum(x['delisted'] for x in X)} in 21 runs; average per trade if each were a total loss {np.mean([x['lost'] for x in X]):+.2%}")
        print(f"  the same trades at Dhan's charges instead of Angel One's: Rs {np.mean([x['save'] for x in X]):.0f} a year cheaper")


if __name__ == "__main__":
    if sys.argv[1] == "paper": print(line())
    else: backtest()
