import numpy as np
from src.research import run_s14 as R, run_s16 as W


def panel(T=420, n=130, seed=1):
    g = np.random.default_rng(seed); c = 100 * np.exp(np.cumsum(g.normal(0.0004, 0.02, (T, n)), axis=0)); o = c * (1 + g.normal(0, 0.004, (T, n)))
    z = dict(dates=np.array([f"D{i:05d}" for i in range(T)]), syms=np.array([f"S{i}" for i in range(n)]), o=o, h=np.maximum(o, c) * 1.005, l=np.minimum(o, c) * 0.995, c=c, val=np.full((T, n), 1e8), med=np.tile(np.arange(n, 0, -1) * 1e6, (T, 1)),
             eq=np.ones((T, n), bool), fac=np.ones((T, n)), div=np.zeros((T, n)), other=np.zeros((T, n), bool), nifty=c.mean(1))
    return z


def cut(z, t): return {k: (v if k == "syms" else v[:t]) for k, v in z.items()}


def test_equity_reconciles_and_risk_is_capped():
    P = R.Panel(panel()); T = list(range(260, 420))
    for stop in W.STOPS:
        out, eq = W.run(P, "M126", stop, T, 0); assert out and abs(eq[-1] - (R.CAP + sum(r["net"] for r in out))) < 1e-6
        assert all(r["buy"] * stop <= R.RISK + 1e-6 and r["buy"] <= R.SLOT + 1e-6 for r in out)
        assert max(sum(r["t0"] <= t < r["t1"] for r in out) for t in T) <= R.SLOTS


def test_no_lookahead():
    z = panel(); full = R.Panel(z); early = R.Panel(cut(z, 340))
    for sig in W.SIG: assert W.rank(full, sig, 339, {}) == W.rank(early, sig, 339, {})
    a, ea = W.run(full, "R126", 0.10, list(range(260, 420)), 3); b, eb = W.run(early, "R126", 0.10, list(range(260, 340)), 3); assert np.allclose(ea[:79], eb[:79])


def test_locked_stock_cannot_be_sold_until_it_trades():
    z = panel(); P = R.Panel(z); T = list(range(260, 420)); base, _ = W.run(P, "M126", 0.10, T, 0); q = next(r for r in base if r["why"] in ("stop", "gap_stop") and r["t1"] < 410)
    ns = np.zeros_like(P.U); ns[q["t1"]:q["t1"] + 3, q["j"]] = True; out, _ = W.run(P, "M126", 0.10, T, 0, lock=(ns, np.zeros_like(P.U)))
    r = next(r for r in out if (r["j"], r["t0"]) == (q["j"], q["t0"])); assert r["t1"] == q["t1"] + 3 and r["stuck"] == 3 and abs(r["px"] - P.O[r["t1"], r["j"]]) < 1e-9
    nb = np.zeros_like(P.U); nb[q["t0"], q["j"]] = True; out, _ = W.run(P, "M126", 0.10, T, 0, lock=(np.zeros_like(P.U), nb)); assert not any((r["j"], r["t0"]) == (q["j"], q["t0"]) for r in out)
