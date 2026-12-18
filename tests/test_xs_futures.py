"""Synthetic test frames (inputs, not market data)."""
import datetime as dt, numpy as np, pandas as pd, yaml, pytest
from src.research import xs_futures as xf

R = yaml.safe_load(open("config/costs.yaml"))


def frame(n_days=12, syms=("A", "B", "C", "D"), drift=None):
    d0 = dt.date(2026, 3, 2)
    days = []
    while len(days) < n_days:
        if d0.weekday() < 5: days.append(d0.isoformat())
        d0 += dt.timedelta(1)
    rows = []
    for s_i, s in enumerate(syms):
        px = 100.0 + 10 * s_i
        for i, d in enumerate(days):
            px *= 1 + (drift or {}).get(s, 0.0)
            for exp in ("2026-03-31", "2026-04-28"):
                rows.append(dict(day=d, TradDt=d, TckrSymb=s, XpryDt=exp, ClsPric=px, UndrlygPric=px, OpnIntrst=1e6 * (1 + 0.01 * i),
                                 TtlTrfVal=1e9, NewBrdLotQty=100.0, TtlTradgVol=1000.0,
                                 exp=dt.date.fromisoformat(exp).toordinal()))
    return pd.DataFrame(rows)


def test_leg_long_profit_and_costs_reduce_it():
    P = xf.Panel(frame(drift={"A": 0.01}))
    net, gross = xf.leg(P, "A", +1, 2, 6, R, slip_bps=0)
    assert gross == pytest.approx(1.01 ** 4 - 1, rel=1e-6)
    assert net < gross
    net2, _ = xf.leg(P, "A", +1, 2, 6, R, slip_bps=10)
    assert net2 < net


def test_leg_short_profits_when_price_falls():
    P = xf.Panel(frame(drift={"A": -0.01}))
    net, gross = xf.leg(P, "A", -1, 2, 6, R, slip_bps=0)
    assert gross > 0


def test_leg_skips_expiry_week_and_jumps():
    P = xf.Panel(frame(n_days=12))
    # exit day close to the near expiry (>= 3 days required) -> falls to the next contract, still tradable
    assert xf.leg(P, "A", +1, 2, 6, R, 0) is not None
    df = frame(); df.loc[(df.TckrSymb == "B") & (df.day == df.day.unique()[4]), ["ClsPric", "UndrlygPric"]] *= 1.5
    P2 = xf.Panel(df)
    assert xf.leg(P2, "B", +1, 2, 6, R, 0) is None   # >12% single-day jump inside window


def test_signal_uses_only_past_data():
    P = xf.Panel(frame(n_days=70, drift={"A": 0.002}))
    sig = xf.signals(P)["REV5 (-ret5d), H=5"]
    full = sig.iloc[40].copy()
    df2 = frame(n_days=70, drift={"A": 0.002}); df2.loc[df2.day == df2.day.unique()[60], "UndrlygPric"] *= 3   # change future only
    sig2 = xf.signals(xf.Panel(df2))["REV5 (-ret5d), H=5"]
    assert full.equals(sig2.iloc[40]) or np.allclose(full.dropna(), sig2.iloc[40].dropna())


def test_run_signal_long_winner_short_loser():
    drift = {"A": 0.01, "B": 0.0, "C": 0.0, "D": -0.01}
    P = xf.Panel(frame(n_days=30, drift=drift))
    sig = pd.DataFrame({"A": 1.0, "B": 0.0, "C": 0.0, "D": -1.0}, index=P.days)   # perfect foresight signal
    uni = pd.DataFrame(True, index=P.days, columns=P.syms)
    per, dropped = xf.run_signal(P, sig, uni, H=3, Q=1, lag=1, rates=R, slip_bps=0, i0=0, i1=len(P.days) - 1)
    assert per and all(p["gross"] > 0 for p in per)
    st = xf.stats(per, 3)
    assert st["mean_bps"] > 0 and st["hit"] == 1.0
