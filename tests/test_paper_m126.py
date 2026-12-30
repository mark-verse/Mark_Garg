import csv, json
import numpy as np
import pytest
from src.research import paper_m126 as p
from src.research import run_s14 as R, run_s16 as W
from tests.test_s16 import cut, panel


def test_rules_are_frozen(): assert p.intact(), "a frozen file changed: the rules may not be edited during the trial"


def evenings(tmp_path, z, a, b, every=1):
    for t in range(a, b, every): last = p.record(R.Panel(cut(z, t + 1)), "D00260", str(tmp_path), "now"); assert not last[0].startswith("MISMATCH"), last
    return last


def test_evening_by_evening_equals_the_backtest_and_choices_come_first(tmp_path):
    z = panel(); evenings(tmp_path, z, 260, 330); P = R.Panel(cut(z, 330)); p.setup(); out, eq = W.run(P, "M126", .10, list(range(260, 330)), 0, lock=p.locks(P))
    f = p.table("fills", str(tmp_path)); d = p.table("decisions", str(tmp_path)); assert {(x[0], x[3]) for x in f if x[2] == "BUY"} == {(P.D[r["t0"]], r["sym"]) for r in out}
    for x in f:
        if x[2] == "BUY": assert any(r[0] < x[0] and r[1] == x[1] and x[3] in r[3].split() for r in d)
    assert abs(float(p.table("equity", str(tmp_path))[-2][1]) - eq[-2]) < .01


def test_a_changed_past_stops_the_job(tmp_path):
    z = panel(); evenings(tmp_path, z, 260, 300); n = len(p.table("equity", str(tmp_path))); z["o"] = z["o"] * 1.01; say = p.record(R.Panel(cut(z, 301)), "D00260", str(tmp_path), "now")
    assert say[0].startswith("MISMATCH") and len(p.table("equity", str(tmp_path))) == n


def test_kill_rule_ends_the_trial_and_sells_at_the_next_open(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "KILL", .02); z = panel(); evenings(tmp_path, z, 260, 420); d = str(tmp_path); s = json.load(open(f"{d}/stopped.json"))["evening"]; P = R.Panel(z); e = p.table("equity", d)
    assert float(next(r for r in e if r[0] == s)[4]) >= 2 and all(float(r[4]) < 2 for r in e if r[0] < s)
    after = P.D[P.D.index(s) + 1]; f = p.table("fills", d); assert not [x for x in f if x[2] == "BUY" and x[0] > s] and not [r for r in p.table("decisions", d) if r[0] >= s]
    end = [x for x in f if x[6] == "trial ended"]; assert all(x[0] == after for x in end); [np.testing.assert_allclose(float(x[5]), P.O[P.D.index(after), list(P.S).index(x[3])] * .999, atol=.006) for x in end]
    assert len([x for x in f if x[2] == "BUY"]) == len([x for x in f if x[2] == "SELL"]) and abs(float(e[-1][1]) - 50000 - sum(float(x[7]) for x in f if x[2] == "SELL")) < .1


def test_nothing_runs_before_the_go_ahead(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(p, "DIR", str(tmp_path)); monkeypatch.setattr(p, "refresh", lambda: pytest.fail("must not run")); assert p.main(["evening"]) == 0 and "NOT STARTED" in capsys.readouterr().out


def test_the_bar_is_judged_once_and_after_all_costs(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "BAR_SESSIONS", 60); monkeypatch.setattr(p, "BAR_TRADES", 3); z = panel(); d = str(tmp_path); bar = {f"D{i:05d}": 15000. + 40 * (i - 260) for i in range(260, 420)}; hit = []
    for t in range(260, 400):
        say = p.record(R.Panel(cut(z, t + 1)), "D00260", d, "now", bar); assert not say[0].startswith("MISMATCH"); hit += [t] * any(x.startswith("VERDICT") for x in say)
    v = json.load(open(f"{d}/verdict.json")); assert len(hit) == 1 and hit[0] >= 320 and v["nifty_fund"] == 40 * (hit[0] - 260) and ("REJECTED" in v["result"]) == (v["strategy"] <= v["nifty_fund"])
    e = {r[0]: r for r in p.table("equity", d)}; assert v["strategy"] <= float(e[v["evening"]][1]) - 50000


def test_the_verdict_is_followed_by_the_luck_check(tmp_path, monkeypatch):
    from src.research import luck
    monkeypatch.setattr(p, "BAR_SESSIONS", 60); monkeypatch.setattr(p, "BAR_TRADES", 3); monkeypatch.setattr(luck, "line", lambda d=None, price=None: "LUCK CHECK here"); z = panel(); bar = {f"D{i:05d}": 15000. + 40 * (i - 260) for i in range(260, 420)}
    for t in range(260, 400):
        say = p.record(R.Panel(cut(z, t + 1)), "D00260", str(tmp_path), "now", bar); v = [i for i, x in enumerate(say) if x.startswith("VERDICT")]
        if v: assert say[v[0] + 1] == "LUCK CHECK here"; return
    raise AssertionError("no verdict")


def bulletin(folder, day, rows):
    """rows: {symbol: (previous close, close)}"""
    (folder / "pd").mkdir(exist_ok=True)
    head = "MKT,SERIES,SYMBOL,SECURITY,PREV_CL_PR,OPEN_PRICE,HIGH_PRICE,LOW_PRICE,CLOSE_PRICE\n"
    (folder / "pd" / f"{day}.txt").write_text(head + "".join(f"N,EQ,{s},x,{a:.2f},{c},{c},{c},{c:.2f}\n" for s, (a, c) in rows.items()))


def three_days(folder):
    for day, n in (("2026-12-01", 0), ("2026-12-02", 1), ("2026-12-03", 2)):
        bulletin(folder, day, {f"S{i}": (100 + i + n - 1, 100 + i + n) for i in range(30)})


def test_a_complete_run_of_bulletins_has_no_gap(tmp_path):
    three_days(tmp_path)
    assert p.gaps(str(tmp_path), "2026-12-01") == []


def test_a_skipped_session_is_found_from_the_previous_closes(tmp_path):
    three_days(tmp_path); (tmp_path / "pd" / "2026-12-02.txt").unlink()
    assert p.gaps(str(tmp_path), "2026-12-01") == [("2026-12-01", "2026-12-03")]


def test_the_evening_run_stops_and_writes_nothing_when_a_session_is_missing(tmp_path, monkeypatch, capsys):
    (tmp_path / "start.json").write_text('{"first_decision_day": "2026-12-23"}')
    monkeypatch.setattr(p, "DIR", str(tmp_path)); monkeypatch.setattr(p, "refresh", lambda: []); monkeypatch.setattr(p, "gaps", lambda: [("2026-12-28", "2026-12-30")]); monkeypatch.setattr(p, "record", lambda *a, **k: pytest.fail("must not write"))
    assert p.main(["evening"]) == 1 and "STOP" in capsys.readouterr().out
