"""Paper broker + journal. Synthetic orders; costs come from the real cost model."""
import csv, datetime as dt, pytest, yaml
from src.core.clock import IST
from src.core.tri import Check, Tri
from src.execution.paper import HEADER, Leg, Order, PaperBroker
from src.risk.gate import Decision

R = yaml.safe_load(open("config/costs.yaml")); NOW = dt.datetime(2026, 12, 15, 10, 30, tzinfo=IST)
ALLOW = Decision(True, [Check("g", Tri.YES, "")], [], []); BLOCK = Decision(False, [Check("g", Tri.UNKNOWN, "x")], [], ["capital_known"])


def order(key="k1", stop=100.0, lots=1): return Order(key, "S9", "NIFTY", [Leg("SELL", "option", 40.0), Leg("BUY", "option", 25.0)], "SELL", lots, 65, 15.0, stop, 85.0)


def broker(tmp_path, clock=None, kill=None):
    return PaperBroker(str(tmp_path / "j" / "trades.csv"), R, 0.05, kill_switch_path=str(kill or tmp_path / "KILL"), clock=clock or (lambda: 0.0))


def test_blocked_decision_writes_nothing(tmp_path):
    b = broker(tmp_path); r = b.enter(order(), BLOCK, NOW)
    assert r.status == "REJECTED" and "capital_known" in r.reason and b.rows() == []


def test_fill_is_journaled_with_header_and_modelled_slippage_note(tmp_path):
    b = broker(tmp_path); r = b.enter(order(), ALLOW, NOW); row = b.rows()[0]
    assert r.status == "FILLED" and list(row) == HEADER and float(row["entry_price"]) == pytest.approx(15 * 0.95) and "GUESS" in row["notes"]


def test_retry_with_same_key_is_idempotent(tmp_path):
    b = broker(tmp_path); b.enter(order(), ALLOW, NOW); r2 = b.enter(order(), ALLOW, NOW)
    assert r2.status == "DUPLICATE_IGNORED" and len(b.rows()) == 1


def test_kill_switch_rejects_entries_even_if_gate_allows(tmp_path):
    k = tmp_path / "KILL"; k.write_text("x"); b = broker(tmp_path, kill=k)
    assert b.enter(order(), ALLOW, NOW).status == "REJECTED"


def test_order_without_stop_is_rejected(tmp_path):
    assert broker(tmp_path).enter(order(stop=None), ALLOW, NOW).status == "REJECTED"


def test_rate_limit_two_per_second(tmp_path):
    b = broker(tmp_path, clock=lambda: 10.0)
    res = [b.enter(order(key=f"k{i}"), ALLOW, NOW).status for i in range(3)]
    assert res == ["FILLED", "FILLED", "REJECTED"]


def test_close_computes_pnl_charges_and_works_with_kill_switch(tmp_path):
    k = tmp_path / "KILL"; b = broker(tmp_path, kill=k); tid = b.enter(order(), ALLOW, NOW).trade_id; k.write_text("x")
    r = b.close(tid, 5.0, [8.0, 3.0], NOW + dt.timedelta(hours=2)); row = b.rows()[-1]
    assert r.status == "FILLED" and row["trade_id"] == tid + "-X"
    assert float(row["net_pnl"]) == pytest.approx(float(row["gross_pnl"]) - float(row["charges"]), abs=0.011)
    assert b.open_positions() == [] and all(c.state is Tri.YES for c in b.reconcile())


def test_double_close_and_unknown_id_rejected(tmp_path):
    b = broker(tmp_path); tid = b.enter(order(), ALLOW, NOW).trade_id; b.close(tid, 5.0, [8.0, 3.0], NOW)
    assert b.close(tid, 5.0, [8.0, 3.0], NOW).status == "REJECTED" and b.close("nope", 1, [1, 1], NOW).status == "REJECTED"


def test_close_with_wrong_leg_count_is_rejected(tmp_path):
    b = broker(tmp_path); tid = b.enter(order(), ALLOW, NOW).trade_id
    assert b.close(tid, 5.0, [8.0], NOW).status == "REJECTED"


def test_foreign_journal_is_never_appended_to(tmp_path):
    p = tmp_path / "j" / "trades.csv"; p.parent.mkdir(); p.write_text("a,b,c\n1,2,3\n")
    with pytest.raises(ValueError): PaperBroker(str(p), R, 0.05)


def test_reconcile_detects_tampered_arithmetic_and_orphans(tmp_path):
    b = broker(tmp_path); tid = b.enter(order(), ALLOW, NOW).trade_id; b.close(tid, 5.0, [8.0, 3.0], NOW)
    rows = b.rows(); rows[-1]["net_pnl"] = "999999"; rows.append({**rows[-1], "trade_id": "TX-X", "notes": "closes:TX"})
    with open(b.journal, "w", newline="") as f: w = csv.DictWriter(f, fieldnames=HEADER); w.writeheader(); w.writerows(rows)
    bad = {c.name for c in b.reconcile() if c.state is Tri.NO}
    assert {"journal_arithmetic", "journal_closes_reference_opens"} <= bad
