"""Hand-made books (test inputs, NOT market data)."""
import datetime as dt, numpy as np, yaml, pytest
from src.backtest import multi_spread as ms

R = yaml.safe_load(open("config/costs.yaml"))


def mk(day, sym, spot, exp, put_px, vol=50, oi=100000, lot=100.0):
    """Puts at strikes 80..120 step 1 priced by put_px(k); one expiry."""
    ks = np.arange(80, 121, 1.0)
    e = dt.date.fromisoformat(exp).toordinal()
    return dict(exp=np.full(len(ks), e), k=ks, ce=np.zeros(len(ks), bool), cls=np.array([put_px(k) for k in ks]),
                stl=np.array([put_px(k) for k in ks]), vol=np.full(len(ks), float(vol)), oi=np.full(len(ks), float(oi)),
                lot=lot, spot=spot)


P = dict(ms.DEFAULT, lookback=2, dte_min=10, dte_max=40, hold=2, slip=0.0, capital=1_000_000.0)


def px(k): return max(0.5, (k - 70) * 0.1)  # rises with strike


def build(exp="2026-02-27", marks=None):
    days = ["2026-02-02", "2026-02-03", "2026-02-04", "2026-02-05", "2026-02-06"]
    spots = [100.0, 100.5, 99.5, 100.2, 100.0]
    book = {}
    for i, d in enumerate(days):
        f = (marks or {}).get(d, px)
        book[(d, "XYZ")] = mk(d, "XYZ", spots[i], exp, f)
    return days, book


def test_put_candidate_strikes_and_edge():
    days, book = build()
    closes = [100.0, 100.5, 99.5, 100.2]
    c = ms.candidates("2026-02-05", "XYZ", book, closes, P)
    put = [x for x in c if not x["call"]]
    assert put and put[0]["Ks"] > put[0]["Kl"] and put[0]["Ks"] <= 100.0
    assert put[0]["credit"] > 0 and put[0]["edge"] > 0


def test_illiquid_candidate_rejected():
    days, book = build()
    book[("2026-02-05", "XYZ")]["vol"][:] = 1
    assert ms.candidates("2026-02-05", "XYZ", book, [100.0, 100.5, 99.5, 100.2], P) == []


def test_corporate_action_gap_skipped():
    days, book = build()
    assert ms.candidates("2026-02-05", "XYZ", book, [100.0, 50.0, 100.0, 100.2], P) == []


def test_simulate_sizes_by_one_percent_and_exits_on_time_stop():
    days, book = build()
    tr, f = ms.simulate(days, book, R, "2026-02-05", "2026-02-06", **{k: v for k, v in P.items() if k not in ("hold",)}, hold=1)
    assert tr, f
    t = tr[0]
    assert t["lots"] * (t["width"] - t["credit"]) * t["lot"] <= 0.01 * 1_000_000 + 1e-6
    assert t["exit"] == "2026-02-06" and t["reason"] == "time"


def test_skips_when_one_lot_exceeds_risk_budget():
    days, book = build()
    tr, f = ms.simulate(days, book, R, "2026-02-05", "2026-02-05", **{**P, "capital": 100.0})
    assert tr == [] and f["skip_size_below_1_lot"] >= 1


def test_stop_triggers_on_adverse_mark():
    bad = lambda k: px(k) * 6          # spread widens massively next day
    days, book = build(marks={"2026-02-06": bad})
    tr, _ = ms.simulate(days, book, R, "2026-02-05", "2026-02-05", **{**P, "hold": 5, "stop_frac": 0.3})
    assert tr and tr[0]["reason"] == "stop" and tr[0]["net"] < 0


def test_never_holds_into_expiry():
    days, book = build(exp="2026-02-16")   # DTE from 02-05 = 11 days; 02-06 is fine, hold would pass expiry-1
    tr, _ = ms.simulate(days, book, R, "2026-02-05", "2026-02-05", **{**P, "hold": 5})
    for t in tr:
        assert dt.date.fromisoformat(t["exit"]).toordinal() < dt.date.fromisoformat("2026-02-16").toordinal() - 1 + 1


def test_loss_never_exceeds_defined_max_loss_plus_costs():
    steep = lambda k: 0.45 * (k - 70)            # slope < 1 per strike point: arbitrage-free vertical
    bad = lambda k: 0.45 * (k - 70) * 3.0        # next day the short leg is far richer: raw buy-back > width
    days, book = build(marks={"2026-02-05": steep, "2026-02-06": bad})
    tr, _ = ms.simulate(days, book, R, "2026-02-05", "2026-02-05", **{**P, "hold": 1, "slip": 0.005})
    assert tr, "expected a trade"
    t = tr[0]
    assert t["gross"] >= -(t["width"] - t["credit"]) * t["lot"] * t["lots"] - 1e-6
    assert t["R"] > -1.5
