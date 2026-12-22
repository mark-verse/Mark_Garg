import types
import numpy as np, pytest
from src.research import run_s14 as R, run_s20 as s


def panel(C, O=None, L=None):
    C = np.array(C, float).reshape(-1, 1); n = len(C); P = types.SimpleNamespace(C=C, O=C.copy() if O is None else np.array(O, float).reshape(-1, 1), D=[f"D{i:03d}" for i in range(n)], S=np.array(["A"]))
    P.L = np.minimum(P.C, P.O) if L is None else np.array(L, float).reshape(-1, 1); P.U = np.ones((n, 1), bool); P.other = np.zeros((n, 1), bool); P.DV = np.zeros((n, 1)); P.cf = np.ones((n, 1)); P.ma200 = np.full((n, 1), 50.); P.ma5 = np.full((n, 1), 1e9)
    P.r1 = np.vstack([[[np.nan]], C[1:] / C[:-1] - 1]); return P


def test_three_straight_falls_above_the_long_average():
    P = panel([100, 99, 98, 97, 98, 97, 96]); k = s.dips(P, 3, 0); assert list(np.where(~np.isnan(k[:, 0]))[0]) == [3] and k[3, 0] == pytest.approx(-.03)
    assert np.isnan(s.dips(P, 3, .05)).all() and np.isnan(s.dips(P, 4, 0)).all(); P.ma200[:] = 200; assert np.isnan(s.dips(P, 3, 0)).all()


def test_buys_next_open_and_sells_the_open_after_the_bounce():
    P = panel([100, 99, 98, 97, 96.5, 98, 99, 99], O=[100, 99, 98, 97, 97, 97, 98.5, 99]); X, _ = s.run(P, s.dips(P, 3, 0), s.bounce(P, "up"), "D000", "D999"); r = X[0]
    assert (r["d0"], r["d1"], r["why"]) == ("D004", "D006", "rule") and r["buy"] / int(8333.33 // (97 * 1.001)) == pytest.approx(97 * 1.001) and r["raw"] == pytest.approx(1.5 * int(8333.33 // (97 * 1.001))) and r["net"] == pytest.approx(r["raw"] - r["slip"] - r["costs"])


def test_ten_session_limit_and_stop_and_locked_circuit():
    down = [100, 99, 98, 97] + [97 - .1 * i for i in range(1, 16)]; X, _ = s.run(P := panel(down), s.dips(P, 3, 0), s.bounce(P, "up"), "D000", "D999"); assert X[0]["days"] == 11 and X[0]["why"] == "rule"      # decided at the 10th close, sold at the next open
    P = panel([100, 99, 98, 97, 97, 80, 78, 79, 79]); K = s.dips(P, 3, 0); B = np.zeros_like(P.U); X, _ = s.run(P, K, B, "D000", "D999"); assert X[0]["why"] == "gap_stop" and X[0]["d1"] == "D005"
    ns = np.zeros_like(P.U); ns[5:7] = True; X, _ = s.run(P, K, B, "D000", "D999", (ns, np.zeros_like(P.U))); assert X[0]["d1"] == "D007"


def test_pass_rule_needs_profit_and_double_the_cost():
    r = lambda raw: dict(raw=raw, slip=10, costs=40, gross=raw - 10, net=raw - 50, buy=8000, t1=1, days=3); f = lambda raw: s.measure([r(raw)], np.array([5e4]))["ok"]; assert f(100) and not f(99) and not f(40)


def test_halves_are_fixed_equal_and_do_not_overlap():
    n = [f"S{i}" for i in range(301)]; a, b = s.halves(n); assert (a, b) == s.halves(n[::-1]) and not set(a) & set(b) and set(a) | set(b) == set(n) and abs(len(a) - len(b)) == 1


def test_locked_half_needs_a_committed_choice(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "load", lambda h: pytest.fail("the locked half was read")); monkeypatch.setattr(s, "FROZEN", str(tmp_path / "no.json")); monkeypatch.setattr(s, "OPENED", str(tmp_path / "o.txt"))
    with pytest.raises(SystemExit): s.open_box()
    (tmp_path / "o.txt").write_text("done")
    with pytest.raises(SystemExit): s.open_box()


def test_a_demerger_drop_is_not_a_dip():
    P = panel([100, 99, 60, 59, 60]); assert not np.isnan(s.dips(P, 3, 0)[3, 0]); P.other[2] = True; assert np.isnan(s.dips(P, 3, 0)).all()
