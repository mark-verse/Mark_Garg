"""Runner: one report shape for every outcome; blocked/closed/unknown/error/'nothing happened' all distinguishable (D-002, D-017)."""
import datetime as dt, json, os, shutil, pytest, yaml
from src.core.clock import IST
from src.core.report import EXIT_CODE, make_report
from src.execution import runner
from src.execution.paper import Leg, Order
from src.execution.runner import Plan, run_day

KEYS = set(make_report("k", "OK", "s", run_at="t").keys())


def mkroot(tmp_path, registry, holidays, settings=None):
    for f in ("config/settings.yaml", "config/dependencies.yaml", "config/parameters.yaml", "config/costs.yaml"):
        os.makedirs(tmp_path / os.path.dirname(f), exist_ok=True); shutil.copy(f, tmp_path / f)
    if settings: (tmp_path / "config/settings.yaml").write_text(yaml.safe_dump(settings))
    os.makedirs(tmp_path / "strategies"); (tmp_path / "strategies/registry.yaml").write_text(yaml.safe_dump(registry))
    os.makedirs(tmp_path / "data/ref")
    with open(tmp_path / "data/ref/holidays.csv", "w") as f:
        f.write("date,state,fo,ind,probed_at,note\n" + "".join(f"{d},{s},,,,\n" for d, s in holidays.items()))
    return str(tmp_path)


def go(root, day, **kw):
    kw.setdefault("git_count", lambda r: 0)
    return run_day(dt.datetime.fromisoformat(day).replace(tzinfo=IST), root, use_cache=False, **kw)


def settings(**o): return {**yaml.safe_load(open("config/settings.yaml")), **o}


def test_shape_is_identical_for_every_outcome(tmp_path):
    reps = []
    root = mkroot(tmp_path / "a", {"S1": {"status": "REJECTED"}}, {"2026-12-15": "TRADING", "2026-12-19": "CLOSED"})
    reps += [go(root, "2026-12-15T10:30:00"), go(root, "2026-12-19T10:30:00"), go(root, "2026-12-22T10:30:00")]        # nothing eligible / closed / unknown
    root2 = mkroot(tmp_path / "b", {"S9": {"status": "PAPER"}}, {"2026-12-15": "TRADING"})
    reps.append(go(root2, "2026-12-15T10:30:00"))                                                                       # ERROR: registry says PAPER, no code
    for r in reps: assert set(r) == KEYS and r["status"] in ("OK", "DEGRADED", "BLOCKED", "NOTHING_TO_DO", "ERROR") and isinstance(r["data"], dict)
    assert reps[-1]["status"] == "ERROR" and "does not exist" in reps[-1]["summary"] and reps[-1]["notify"]


def test_unknown_inputs_make_status_degraded_never_nothing_to_do(tmp_path):
    import yaml as _y
    s = {**_y.safe_load(open("config/settings.yaml")), "capital_inr": None}   # hermetic: this test is about UNKNOWN capital, whatever the live setting is
    root = mkroot(tmp_path, {"S1": {"status": "REJECTED"}}, {"2026-12-15": "TRADING"}, settings=s)
    r = go(root, "2026-12-15T10:30:00")
    assert r["status"] == "DEGRADED" and "capital_known" in r["unknowns"] and r["data"]["trades_placed"] == 0
    assert "no strategy is eligible" in r["data"]["reason"] and EXIT_CODE[r["status"]] == 10


def test_unknown_calendar_day_is_reported_not_assumed_closed_or_open(tmp_path):
    root = mkroot(tmp_path, {}, {})
    r = go(root, "2026-12-15T10:30:00"); assert r["data"]["day_state"] == "UNKNOWN" and "trading_day" in r["unknowns"]


def test_run_log_distinguishes_ran_from_did_not_run(tmp_path):
    root = mkroot(tmp_path, {}, {"2026-12-15": "TRADING"}); go(root, "2026-12-15T10:30:00")
    line = json.loads(open(os.path.join(root, "state/run_log.jsonl")).read().splitlines()[-1])
    assert line["date"] == "2026-12-15" and line["source"] == "runner" and line["trades_placed"] == 0


def fake_strategy(plan_overrides, order_key="p1"):
    class M:
        @staticmethod
        def plan(ctx): return [Plan(Order(order_key, "S9", "NIFTY", [Leg("SELL", "option", 40.0), Leg("BUY", "option", 25.0)], "SELL", 1, 65, 15.0, 100.0, 85.0), plan_overrides)]
    return lambda sid: M


def test_incident_missing_capital_blocks_a_plan_that_otherwise_looks_perfect(tmp_path):
    root = mkroot(tmp_path, {"S9": {"status": "PAPER"}}, {"2026-12-15": "TRADING"}, settings(capital_inr=None))
    r = go(root, "2026-12-15T10:30:00", loader=fake_strategy(dict(max_loss_per_lot=4000, lots=1)), journal=os.path.join(root, "j.csv"))
    assert r["status"] == "BLOCKED" and "capital_known" in r["data"]["blocked"][0]["unknown"]
    assert not os.path.exists(os.path.join(root, "j.csv")) or open(os.path.join(root, "j.csv")).read().count("\n") == 1   # header only


def test_strategy_cannot_override_runner_owned_fields(tmp_path):
    root = mkroot(tmp_path, {"S9": {"status": "PAPER"}}, {"2026-12-15": "TRADING"}, settings(capital_inr=1_000_000))
    r = go(root, "2026-12-15T10:30:00", loader=fake_strategy(dict(kill_switch=False)), journal=os.path.join(root, "j.csv"))
    assert r["status"] == "ERROR" and "runner-owned" in r["summary"]


def test_account_state_losses_in_row_and_week():
    rows = [dict(trade_id="A-X", date="2026-12-15", net_pnl="-100", exit_time="2026-12-15T10:00"), dict(trade_id="B-X", date="2026-12-15", net_pnl="-50", exit_time="2026-12-15T11:00")]
    s = runner.account_state(rows, 100000, dt.date(2026, 12, 15))
    assert s["losses_in_row_today"] == 2 and s["day_pnl"] == -150 and s["equity"] == 99850 and s["peak_equity"] == 100000
