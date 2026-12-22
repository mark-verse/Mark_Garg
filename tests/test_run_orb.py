"""End-to-end plumbing of the S8 driver on synthetic stock-days (test inputs, not market data): windows, skips counted, stages run."""
import csv
from src.research import run_orb
from tests.test_orb import breakout_up, day


def fake_load(symbol, root="x"):
    days = {"2024-06-03": breakout_up(), "2024-06-04": day(), "2025-02-03": breakout_up(), "2025-02-04": day({3: (100, 104, 96, 100)})}
    return days, dict(files=1, days_seen=4, usable=4, partial=0, ca_unknown=0, bars_after_1514_ignored=0, duplicate_minutes=0)


def test_train_and_test_windows_split_on_the_fixed_date_and_every_skip_is_counted(monkeypatch):
    monkeypatch.setattr(run_orb, "load_stock", fake_load); monkeypatch.setattr(run_orb, "UNIV_FILE", None)
    monkeypatch.setattr(run_orb.csv, "DictReader", lambda f: [{"symbol": "AAA"}])
    tr, sk, q, _ = run_orb.collect("train", [0.02])
    assert list(tr[0.02]) == ["2024-06-03"] and sk[0.02]["no_signal"] == 1
    te, sk2, _, kept = run_orb.collect("test", [0.02], keep_bars=True)
    assert list(te[0.02]) == ["2025-02-03"] and sk2[0.02]["wide_range"] == 1 and ("2025-02-03", "AAA") in kept


def test_stage_a_and_b_run_and_charge_costs_on_every_trade(monkeypatch):
    monkeypatch.setattr(run_orb, "load_stock", fake_load); monkeypatch.setattr(run_orb, "UNIV_FILE", None); monkeypatch.setattr(run_orb.csv, "DictReader", lambda f: [{"symbol": "AAA"}])
    plans, *_ = run_orb.collect("train", [0.02])
    A = run_orb.stage_a(plans[0.02], run_orb.RATES); B, sk = run_orb.stage_b(plans[0.02], run_orb.RATES)
    assert len(A) == len(B) == 1 and A[0]["costs"] > 0 and B[0]["costs"] > 0
    zero = {k: (0 if k.startswith("eq_") else v) for k, v in run_orb.RATES.items()}
    assert run_orb.stage_a(plans[0.02], zero)[0]["costs"] == 0       # no-cost comparison figure really is cost-free
