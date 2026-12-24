"""S23: tax per April-March year, fund charges, yearly rebalancing, GTT limit stops, fund series."""
import os
import numpy as np, pytest
from src.research import run_s14 as R, run_s23 as S


def test_tax_year_starts_in_april():
    assert S.fy("2024-03-31") == 2023 and S.fy("2024-04-01") == 2024


def test_short_term_gain_is_taxed_after_losses_of_the_same_year():
    assert S.tax([("2024-05-01", "2024-08-01", 1000.0), ("2024-06-01", "2025-02-01", -400.0)]) == pytest.approx(.208 * 600)


def test_loss_is_carried_forward_but_not_backward_and_expires_after_eight_years():
    loss = ("2012-05-01", "2012-08-01", -500.0)
    assert S.tax([loss, ("2013-05-01", "2013-08-01", 800.0)]) == pytest.approx(.208 * 300)
    assert S.tax([("2011-05-01", "2011-08-01", 800.0), loss]) == pytest.approx(.208 * 800)
    assert S.tax([loss, ("2020-05-01", "2020-08-01", 500.0)]) == 0 and S.tax([loss, ("2021-05-01", "2021-08-01", 500.0)]) == pytest.approx(.208 * 500)


def test_more_than_twelve_months_is_free_up_to_the_yearly_exemption():
    assert S.tax([("2023-05-02", "2024-05-02", 1000.0)]) == pytest.approx(208)          # exactly 12 months is still short-term
    assert S.tax([("2023-05-02", "2024-05-03", 100_000.0)]) == 0
    assert S.tax([("2023-05-02", "2024-05-03", 225_000.0)]) == pytest.approx(.13 * 100_000)


def test_gold_and_liquid_funds_have_no_exemption():
    assert S.tax([("2023-05-02", "2024-05-03", 1000.0)], "gold") == pytest.approx(130) and S.tax([("2024-05-02", "2024-08-03", 1000.0)], "gold") == pytest.approx(312)
    assert S.tax([("2023-05-02", "2026-05-03", 1000.0)], "cash", slab=.052) == pytest.approx(52)


def test_fund_charges_equal_the_share_charges_except_stt():
    b, s = 15_000.0, 16_000.0; want = R.cost(b, s) - .001 * (b + s)
    assert S.charge(b, 0, "cash") + S.charge(0, s, "cash") == pytest.approx(want) and S.charge(b, 0, "eq") + S.charge(0, s, "eq") == pytest.approx(want + .00001 * s)


def test_taxable_gain_leaves_out_stt_and_dividends():
    r = dict(q=10, buy=1000.0, px=120.0, costs=R.cost(1000.0, 1198.8), net=0.0); x = 10 * 120 * .999
    assert S.taxable(r, 1.0) == pytest.approx(x - 1000 - (r["costs"] - .001 * (1000 + x)))


DAYS = ["2020-03-30", "2020-03-31", "2020-04-01", "2020-04-02", "2021-04-01", "2021-04-05"]


def test_core_returns_to_its_weights_each_april_and_counts_the_fall():
    N = np.array([100, 50, 100, 200, 200, 200.0]); r = S.core(DAYS, N, np.full(6, 10.0), np.ones(6), 9, (.5, .5), 1.0)
    assert r["drop"] == pytest.approx(25, abs=.2) and r["low"] == "2020-03-31"                          # Nifty halves, so half of the account halves
    assert r["eq"][3] == pytest.approx(75_000, rel=.005)                                               # one half doubles after the April reset
    assert r["weights"]["2021-04-01"][:2] == pytest.approx([.5, .5], abs=.002) and list(r["weights"]) == ["2020-03-30", "2020-04-01", "2021-04-01"]


def test_core_sold_after_a_reset_is_taxed_per_lot():
    N = np.array([100, 100, 100, 200, 200, 200.0]); r = S.core(DAYS, N, np.full(6, 10.0), np.ones(6), 9, (.5, .5), 1.0)      # 12,500 of Nifty sold in April 2021 after more than a year: free; gold sold a few days after buying at a small loss
    assert r["tax"] == 0 and r["net"] == pytest.approx(25_000, rel=.02)


def test_idle_cash_earns_nothing_until_the_liquid_fund_exists():
    L = np.array([np.nan, np.nan, 1, 1, 1.1, 1.1]); r = S.core(DAYS, np.ones(6), np.ones(6), L, 2, (1, 0), 0.0); x = 50_000 * 1.1
    assert list(r["eq"][:2]) == [50_000, 50_000] and r["net"] == pytest.approx(5_000 - .001 * (50_000 + x) - S.charge(50_000, 0, "cash") - S.charge(0, x, "cash"), abs=10) and r["tax"] == pytest.approx(.312 * r["net"])
    assert S.core(DAYS, np.ones(6), np.ones(6), L, 9, (1, 0), 0.0)["net"] == 0


def test_core_works_when_the_liquid_fund_has_no_price_in_the_whole_window():
    r = S.core(DAYS, np.array([100, 50, 100, 100, 100, 100.0]), np.ones(6), np.full(6, np.nan), 6, (1, 0), .5); assert np.isfinite(r["eq"]).all() and r["drop"] == pytest.approx(25, abs=.2)


def test_core_takes_from_the_liquid_fund_what_the_april_reset_needs():
    N = np.array([100, 50, 50, 50, 50, 50.0]); r = S.core(DAYS, N, np.ones(6), np.ones(6), 0, (1, 0), .5); w = r["weights"]["2020-04-01"]
    assert w[0] == pytest.approx(.5, abs=.003) and w[2] == pytest.approx(.5, abs=.005)


def test_gtt_limit_stop_fails_only_when_the_whole_day_is_below_the_limit():
    assert S.gtt(100.0, 101, 102) == "filled" and S.gtt(100.0, 98.5, 99.5) == "late" and S.gtt(100.0, 95, 98.9) == "failed" and S.gtt(100.0, 99.2, 99.3) == "filled"


@pytest.mark.skipif(not os.path.exists("data/raw/etf_daily.csv"), reason="needs the NSE bulletins")
def test_fund_series_has_no_split_left_and_every_split_is_a_real_price_step():
    raw = S.rows()
    for (s, d), f in S.SPLIT.items():
        a = raw[s]; i = [r[0] for r in a].index(d); assert abs(a[i][2] * f / a[i - 1][2] - 1) < .06, (s, d)
    for s in ("NIFTYBEES", "GOLDBEES"): D, O, C = S.series(s); assert np.abs(C[1:] / C[:-1] - 1).max() < .14 and len(D) == len(set(D))
