import pytest
from src.risk.limits import max_lots, halt_reason


def test_max_lots():
    assert max_lots(500000, 1200) == 4      # 5000 budget / 1200
    assert max_lots(100000, 1500) == 0      # one lot exceeds 1%
    with pytest.raises(ValueError):
        max_lots(0, 10)


def test_halts():
    ok = dict(capital=1e5, day_pnl=0, week_pnl=0, peak_equity=1e5, equity=1e5,
              open_positions=0, losses_in_row_today=0)
    assert halt_reason(**ok) is None
    assert halt_reason(**{**ok, "day_pnl": -2000}) == "DAILY_LOSS"
    assert halt_reason(**{**ok, "week_pnl": -4000}) == "WEEKLY_LOSS"
    assert halt_reason(**{**ok, "equity": 92000}) == "MAX_DRAWDOWN"
    assert halt_reason(**{**ok, "losses_in_row_today": 2}) == "TWO_LOSSES_IN_ROW"
    assert halt_reason(**{**ok, "open_positions": 3}) == "MAX_POSITIONS"
