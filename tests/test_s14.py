import numpy as np, pytest
from src.research import run_s14 as R, daily_panel as DP


def make(T=300, N=3, **kw):
    c = np.full((T, N), 100.0); z = dict(dates=np.array([f"d{t:04d}" for t in range(T)]), syms=np.array(list("ABC")[:N]), o=c.copy(), h=c * 1.001, l=c * 0.999, c=c.copy(), prev=c.copy(), val=np.full((T, N), 1e9),
             med=np.full((T, N), 1e9), eq=np.ones((T, N), bool), fac=np.ones((T, N)), div=np.zeros((T, N)), other=np.zeros((T, N), bool), nifty=np.arange(1.0, T + 1)); return z


def go(z, monkeypatch, buy_at, hold=5, lo="d0260", hi="d0299"):
    P = R.Panel(z); monkeypatch.setattr(R, "signal", lambda P_, n, t: [0] if t == buy_at else []); return R.run(P, "PULL_F0", lo, hi)


def test_cost_matches_hand_sum():       # Rs 8,333 bought and sold: brokerage 8.333 x2, STT 0.1% both, stamp 0.015% buy, DP 20, GST 18%
    t = 16666; br = 16.666; ex = t * 0.000030699; se = t * 1e-6
    assert R.cost(8333, 8333) == pytest.approx(br + ex + se + 0.18 * (br + ex + se + 20) + 20 + 16.666 + 8333 * 0.00015)


def test_entry_next_open_time_exit_and_no_lookahead(monkeypatch):
    z = make(); z["o"][271] = 101; z["h"][271] = 101.2; r = go(z, monkeypatch, 270)
    assert len(r) == 1 and r[0]["t0"] == 271 and r[0]["t1"] == 276 and r[0]["why"] == "rule" and r[0]["buy"] == pytest.approx(82 * 101 * 1.001)


def test_split_and_dividend_leave_no_fake_loss(monkeypatch):
    z = make()
    for k in "ohlc": z[k][273:, 0] = z[k][273:, 0] / 2 - (0 if k else 0)
    z["fac"][273, 0] = 2.0; z["div"][274, 0] = 1.0
    r = go(z, monkeypatch, 270)[0]; q = 83
    assert r["why"] == "rule" and r["gross"] == pytest.approx(q * 100 * 0.999 - q * 100 * 1.001 + q * 2 * 1.0)      # two shares after the split, Rs 1 each


def test_gap_through_stop_fills_at_open(monkeypatch):
    z = make()
    for k in "ohlc": z[k][273:, 0] = 90
    r = go(z, monkeypatch, 270)[0]; assert r["why"] == "gap_stop" and r["gross"] == pytest.approx(83 * (90 * 0.999 - 100.1))


def test_sold_before_demerger(monkeypatch):
    z = make(); z["other"][273, 0] = True; r = go(z, monkeypatch, 270)[0]; assert r["t1"] == 272 and r["why"] == "event"


def test_control_equals_real_when_all_stocks_identical(monkeypatch):
    z = make(); P = R.Panel(z); monkeypatch.setattr(R, "signal", lambda P_, n, t: [0] if t == 270 else []); r = R.run(P, "PULL_F0", "d0260", "d0299")
    p, avg = R.control(P, r, 50); assert avg == pytest.approx(r[0]["net"], abs=20)


def test_canon_follows_official_chain():
    M = {"LTI": [("2022-12-05", "LTIM")], "LTIM": [("2026-02-27", "LTM")]}; assert DP.canon("LTI", "2020-01-01", M) == "LTM" and DP.canon("LTIM", "2026-03-01", M) == "LTIM"
