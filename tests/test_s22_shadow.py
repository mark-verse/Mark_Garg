import csv
from types import SimpleNamespace
import numpy as np, pytest
from src.data.index_events import parse
from src.research import ai_shadow as A, run_s14 as R, run_s22 as S


def test_release_is_read_with_its_dates_and_wrapped_notes_do_not_switch_the_index():
    t = """These changes shall become effective from September 30, 2024 (close of September 27, 2024).
      a) Nifty 50
      The following companies are being excluded:
            1     LTIMindtree Ltd.                 LTIM
      The following companies are being included:
            1     Trent Ltd.                       TRENT
      b) Nifty Next 50
      The following companies are being included:
            1     LTIMindtree Ltd.                 LTIM
    1.  All 7 constituents in the table above which are constituents of reconstituted Nifty 100 but are not part of
         Nifty 50
            2     NHPC Ltd.                        NHPC
      c) Nifty 500
      The following companies are being excluded:
            1     Some Ltd.                        SOME"""
    d = ("2024-09-30", "2024-09-27")
    assert parse(t) == [("N50", "OUT", "LTIM", *d), ("N50", "IN", "TRENT", *d), ("NN50", "IN", "LTIM", *d), ("NN50", "IN", "NHPC", *d)]


def test_saved_events_enter_after_publication_and_keep_first_published_list():
    E = list(csv.DictReader(open("data/ref/index_events.csv"))); assert len(E) == 375 and all(e["published"] < e["effective"] for e in E)
    q = {(e["published"], e["symbol"]): e for e in E}; assert q[("2020-02-18", "NAUKRI")]["later_moved_or_void"] == "void" and q[("2020-06-10", "NAUKRI")]["later_moved_or_void"] == ""


def test_gates_need_every_condition():
    mk = lambda y, x, n: [dict(b=f"{y}-03-30", pub=f"{y}-02-{i + 10}", net=x + i, ex=x + i) for i in range(n)]
    good = sum((mk(y, 100, 5) for y in range(2015, 2027)), []); assert all(S.gates(good, good).values())
    late = [t if t["b"] < "2022" else dict(t, net=-50, ex=-50) for t in good]; g = S.gates(late, late); assert not g["b 2022-26"] and g["a all years"]


def panel(O, L=None, C=None):
    O = np.array(O, float)[:, None]; C = O if C is None else np.array(C, float)[:, None]; L = np.minimum(O, C) if L is None else np.array(L, float)[:, None]; z = np.zeros_like(O)
    return SimpleNamespace(D=[f"2027-01-{i + 1:02d}" for i in range(len(O))], S=np.array(["AAA"]), O=O, H=np.maximum(O, C) + 1, L=L, C=C, DV=z, cf=z + 1, other=z.astype(bool))


def test_outcome_stop_time_exit_and_open():
    n, p = A.outcome(panel([100, 100, 100, 85, 85]), "2027-01-01", "AAA"); q = 49; e = 100.1; x = 85 * .999
    assert n == round(q * x - q * e - R.cost(q * e, q * x), 2) and p < -15
    up = [100] * 2 + [110] * 23; n, p = A.outcome(panel(up), "2027-01-01", "AAA"); assert 8 < p < 10
    assert A.outcome(panel([100] * 10), "2027-01-01", "AAA") == "open"


def test_log_refuses_late_double_and_unknown(tmp_path):
    f = tmp_path / "dec.csv"; f.write_text("made_on,sleeve,action,candidates_in_order,logged_at\n2026-12-23,1,BUY,AAA BBB,x\n"); k = dict(d=str(tmp_path), dec=str(f)); ok = "2026-12-23T21:00:00+05:30"
    A.log("2026-12-23", "1", "AAA", "go", "60", "why", now=ok, **k)
    for a, now in ((("2026-12-23", "1", "AAA", "no-go", "60", "w"), ok), (("2026-12-23", "1", "ZZZ", "go", "60", "w"), ok), (("2026-12-23", "1", "BBB", "go", "60", "w"), "2026-12-24T09:15:00+05:30"), (("2026-12-23", "1", "BBB", "maybe", "60", "w"), ok)):
        with pytest.raises(SystemExit): A.log(*a, now=now, **k)
    assert [r["symbol"] for r in A.ratings(str(tmp_path))] == ["AAA"]
    P = panel([100] * 3); P.D = ["2026-12-23", "2026-12-24", "2026-12-28"]; assert "1 candidates were never rated" in A.score(P, now="2026-12-28T21:00:00+05:30", **k)[0]


def test_verdict_can_pass_and_can_fail():
    rng = np.random.default_rng(1); mk = lambda edge: [dict(signal=s, call=c, conf=70 if c == "go" else 30, pct=(edge if c == "go" else -edge) + rng.normal()) for s in range(12) for c in ("go", "no-go") * 3]
    assert A.verdict(mk(3))["result"] == "FILTERS LOSERS" and A.verdict(mk(3))["due"]; assert A.verdict(mk(-3))["result"] == "DOES NOT FILTER LOSERS"
