"""Portfolio rules on hand-made plans (test inputs). Each test is a PROMPT §6 rule or a pre-registered S8 convention."""
import yaml
from src.backtest.orb import Plan
from src.backtest.orb_portfolio import run_day

R = yaml.safe_load(open("config/costs.yaml"))


def plan(entry_idx=20, exit_idx=300, entry=100.0, exit_=101.0, dist=2.0, rng=0.005, side=1):
    return Plan(side, entry_idx, entry, entry - side * dist, dist, exit_idx, exit_, "time", rng)


def test_at_most_three_positions_open_and_the_rest_are_counted():
    t, sk = run_day([(f"S{i}", plan(entry_idx=20 + i)) for i in range(5)], 500_000, 500, R)
    assert len(t) == 3 and sk["max_open"] == 2


def test_two_consecutive_losses_stop_new_entries_that_day():
    loss = dict(exit_=98.0)          # stopped out quickly
    c = [("A", plan(entry_idx=20, exit_idx=30, **loss)), ("B", plan(entry_idx=21, exit_idx=31, **loss)), ("C", plan(entry_idx=40))]
    t, sk = run_day(c, 500_000, 500, R)
    assert [x["symbol"] for x in t] == ["A", "B"] and sk["halt_consec_losses"] == 1


def test_cash_caps_quantity_and_zero_quantity_is_skipped_and_counted():
    t, sk = run_day([("A", plan(entry=1000.0, dist=1.0))], 50_000, 500, R)     # risk allows 500 sh, cash allows 50
    assert t[0]["qty"] == 50
    t2, sk2 = run_day([("A", plan(entry=60_000.0, dist=10.0))], 50_000, 500, R)
    assert t2 == [] and sk2["qty_lt_1"] == 1


def test_cash_comes_back_after_exit_so_a_later_trade_can_use_it():
    c = [("A", plan(entry_idx=20, exit_idx=50, entry=1000.0, exit_=1002.0, dist=1.0)), ("B", plan(entry_idx=60, entry=1000.0, exit_=1002.0, dist=1.0))]
    t, _ = run_day(c, 50_000, 500, R)
    assert [x["qty"] for x in t] == [50, 50]   # after A exits, cash is back (A made money)


def test_same_minute_tie_goes_to_smaller_range_and_exit_frees_cash_before_entry():
    c = [("WIDE", plan(entry_idx=20, rng=0.009, entry=1000.0, dist=1.0)), ("TIGHT", plan(entry_idx=20, rng=0.002, entry=1000.0, dist=1.0))]
    t, sk = run_day(c, 50_000, 500, R)
    assert [x["symbol"] for x in t] == ["TIGHT"] and sk["qty_lt_1"] == 1   # TIGHT takes all the cash; WIDE gets qty 0 and is counted


def test_daily_loss_limit_halts_entries():
    big = [("A", plan(entry_idx=20, exit_idx=30, entry=100.0, exit_=90.0, dist=20.0))]    # loses ~ risk*0.5... sized by 500 risk
    big[0][1].exit_px = 60.0                                                              # forced large loss
    t, sk = run_day(big + [("B", plan(entry_idx=40))], 10_000, 500, R)                    # capital 10k: 2% = 200
    assert [x["symbol"] for x in t] == ["A"] and sk["halt_daily_loss"] == 1
