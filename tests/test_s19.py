import pytest
from src.backtest import orb, orb_portfolio
from src.research import run_s19 as s


def P(entry=100., stop=2., ex=103., gap=.03): return orb.Plan(1, 6, entry, entry - stop, stop, 100, ex, "time", -gap)


def test_filters_and_biggest_gap_first_and_small_orders_skipped():
    L = [("2024-01-01", "A", .03, .9, 5, P()), ("2024-01-01", "B", .05, .9, 5, P(gap=.05)), ("2024-01-01", "LOWVOL", .05, .9, 1, P()), ("2024-01-01", "CALM", .05, .4, 9, P()), ("2024-01-01", "SMALLGAP", .021, .9, 9, P())]
    T = s.trades(L, s.GRID["G3_R75_V2"]); assert [t["symbol"] for t in T] == ["B", "A"] and all(t["notional"] >= s.MIN_ORDER for t in T)
    wide = [("2024-01-01", "W", .05, .9, 5, P(stop=5.))]; assert s.trades(wide, s.GRID["G3_R75_V2"]) == []            # Rs 500 / 5 = 100 shares = Rs 10,000: too small


def test_default_portfolio_unchanged_without_min_order():
    assert orb_portfolio.run_day([("W", P(stop=5.))], 50_000., 500., s.RATES)[0][0]["qty"] == 100


def test_box_opens_only_with_a_committed_choice_and_only_once(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "candidates", lambda *a: pytest.fail("locked data was read")); monkeypatch.setattr(s, "FROZEN", str(tmp_path / "no.json")); monkeypatch.setattr(s, "OPENED", str(tmp_path / "o.txt"))
    with pytest.raises(SystemExit): s.open_box()
    (tmp_path / "o.txt").write_text("done")
    with pytest.raises(SystemExit): s.open_box()


def test_watch_list_is_the_one_before_the_day(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path); (tmp_path / "data/raw/watch").mkdir(parents=True); monkeypatch.setattr(s.dp, "renames", lambda: {}); monkeypatch.setattr(s.dp, "canon", lambda x, d, r: x)
    (tmp_path / "data/raw/watch/2024-01-01.csv").write_text("A,5,100,100,100\nB,20,100,100,100\n"); (tmp_path / "data/raw/watch/2024-01-02.csv").write_text("A,20,100,100,100\nB,20,100,1,100\n")
    k = s.kept_out(["2024-01-02", "2024-01-03"]); assert k["2024-01-02"] == {"A"} and k["2024-01-03"] == {"B"}
