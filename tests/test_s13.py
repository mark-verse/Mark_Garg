import numpy as np, pytest
from src.data import nse_events as E
from src.research import run_s13 as R


@pytest.mark.parametrize("side", [1, -1])
def test_fast_plan_matches_reference_engine(side):
    rng = np.random.default_rng(1)
    for _ in range(150):
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0012, 360))); o = np.r_[100, c[:-1]] * (1 + rng.normal(0, 0.0004, 360))
        b = np.c_[o, np.maximum(o, c) * 1.0003, np.minimum(o, c) * 0.9997, c]; ei = int(rng.integers(20, 326))
        a, f = R.plan(b, side, 0.006, 0.0003, ei), R.fast_plan(b, side, 0.006, 0.0003, ei)
        assert (a.exit_idx, a.exit_reason) == (f.exit_idx, f.exit_reason) and a.exit_px == pytest.approx(f.exit_px) and a.stop_px == pytest.approx(f.stop_px)


def test_purposes():
    q = E.parse_purpose
    assert q("BONUS 2:1")["factor"] == 3 and q("BONUS 1:2")["factor"] == 1.5
    assert q("FV SPLT FRM RS 5 TO RE 1")["factor"] == 5 and q("FVSPLT FRM RS 10 TO RS 2")["factor"] == 5
    assert q("AGM/DIV-RS5/SPLDIV-RS4")["div"] == 9 and q("INTERIM DIVIDEND")["div"] is None and q("DIV - RE 0.80 PER SH")["div"] == 0.8
    assert q("RIGHTS 1:14 @PRM RS 530")["other"] and q("RGHTS 6:179 PRM RS 1810")["other"] and q("SCH AGMT-BONUS DEBT1:1")["factor"] == 1
    assert q("BON 1:1/SPLIT RS.10TORS.2")["factor"] == 10 and q("BON 1:2/DIV-RS 1.10 PS")["factor"] == 1.5 and q("AGM/FV SPLT FRM 10 TO 1")["factor"] == 10
    assert q("BONUS- 1:2")["factor"] == 1.5 and q("BON 1:1/SPLIT RS10 TO RE1")["factor"] == 20 and q("FV SPLT FRM RS 10 TO 2")["factor"] == 5 and q("BON-1:25/SPLIT RS10TORS.5")["factor"] == pytest.approx(2.08)
    assert q("SCH AGMT-BONUS NCRPS 4:1")["factor"] == 1 and q("SPL INT DIV RS 12 P SH")["factor"] == 1 and q("AGM/DIV-FIN RS12+SPL RS5")["factor"] == 1
    assert E._iso("2026-01-14") == "2026-01-14" and E._iso("13/09/2022") == "2022-09-13"
