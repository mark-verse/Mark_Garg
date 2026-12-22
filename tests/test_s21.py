import pytest
from src.research import run_s21 as s


def chain(px): return {k: (v, 10) for k, v in px.items()}


def world(end):
    D = ["2024-01-04", "2024-01-05", "2024-01-11"]; spot = dict(zip(D, (10000., 10000., end))); P = chain({9900.: 30., 9850.: 20.}); C = chain({10100.: 30., 10150.: 20.})
    return spot, {D[0]: {("2024-01-04", "PE"): {}}, D[1]: {("2024-01-11", "PE"): P, ("2024-01-11", "CE"): C}, D[2]: {("2024-01-11", "PE"): P}}


def go(end, v=("condor", .01, .004)): return s.run(*world(end), v, slip=0., floor=0., scale=False)[0][0]


def test_quiet_week_keeps_the_credit_and_a_crash_loses_no_more_than_the_cap():
    t = go(10000.); assert t["credit"] == 20 * 65 and t["net"] == pytest.approx(1300 - t["cost"]) and t["legs"] == [("PE", 9900., 9850.), ("CE", 10100., 10150.)]
    x = go(7000.); assert x["raw"] == pytest.approx((20 - 50) * 65) and -x["net"] == pytest.approx(x["cap"] + x["stt"]) and x["stt"] == pytest.approx(2850 * 65 * .0015)      # the only thing beyond the cap is the tax on the exercised wing
    assert go(13000.)["raw"] == x["raw"]


def test_one_sided_spread_and_partial_loss():
    t = go(9880., ("put", .01, .004)); assert t["credit"] == 650 and t["raw"] == pytest.approx((10 - 20) * 65)


def test_untraded_strike_is_not_used():
    c = chain({9900.: 30., 9850.: 20., 9800.: 15.}); c[9900.] = (30., 0); assert s.pick(c, 10000., .01, .004, "PE")[:2] == (9850., 9800.)


def test_old_prices_are_scaled_to_today():
    sp, ch = world(10000.); a = s.run(sp, ch, ("put", .01, .004), slip=0., floor=0.)[0][0]; sp["2024-01-11"] = 20000.; b = s.run(sp, ch, ("put", .01, .004), slip=0., floor=0.)[0][0]; assert b["credit"] == 2 * a["credit"]
