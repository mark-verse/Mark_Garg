"""S24: the luck test, the Dhan cost comparison and the paper trial's closed trades."""
import csv
import numpy as np, pytest
from src.research import luck as L, run_s14 as R


def test_one_lucky_winner_is_not_more_than_luck():
    s = L.stats([.50] + [-.01] * 20)
    assert s["mean"] > 0 and s["median"] < 0 and s["without_best3"] < 0 and not L.more_than_luck(s)


def test_a_steady_edge_passes_all_four():
    s = L.stats([.02, .01, .03, .015, .025] * 20)
    assert L.more_than_luck(s) and s["t"] > 2


def test_without_best3_removes_exactly_the_three_best():
    assert L.stats([10, 9, 8, 1, 2, 3])["without_best3"] == pytest.approx(2)


def test_trades_needed_for_two_standard_errors():
    x = [.11, -.09] * 50                       # average 1%, spread 10%
    assert L.stats(x)["needed"] == pytest.approx((2 * np.std(x, ddof=1) / .01) ** 2, rel=.001)
    assert L.stats([-.01, -.02])["needed"] is None


def test_months_compare_the_account_with_the_same_money_in_the_fund():
    D = ["2026-01-01", "2026-01-30", "2026-02-27"]
    m = L.monthly(D, [50_000, 50_300, 50_200], [100, 101, 103.02])      # fund on Rs 15,000: +150, then +300
    assert m == pytest.approx([300 - 150, -100 - 303])                   # the fund is bought once: 150 units


def test_dhan_costs_less_by_the_brokerage_and_the_depository_fee():
    assert R.cost(5000, 5000) - L.dhan_cost(5000, 5000) == pytest.approx(1.18 * 10 + 1.18 * 20 - 14.75)


def test_closed_paper_trades_are_paired_by_sleeve(tmp_path):
    rows = [["date", "sleeve", "side", "symbol", "qty", "price", "why", "net", "logged_at"],
            ["2026-12-24", "1", "BUY", "AAA", "6", "100.00", "entry", "", "x"], ["2026-12-31", "2", "BUY", "BBB", "1", "50.00", "entry", "", "x"],
            ["2027-01-04", "1", "SELL", "AAA", "6", "110.00", "rule", "30.00", "x"]]
    with open(tmp_path / "fills.csv", "w", newline="") as h: csv.writer(h).writerows(rows)
    fund = {"2026-12-24": (100.0, 101.0), "2027-01-04": (102.0, 104.0)}      # (open, close): sold by rule at the open
    assert L.closed(str(tmp_path), lambda d: fund[d]) == pytest.approx([30 / 600 - .02])
    assert "1 closed trade" in L.line(str(tmp_path), lambda d: fund[d])
