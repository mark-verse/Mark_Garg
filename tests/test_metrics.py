import math, pytest
from src.backtest.metrics import summary, max_drawdown


def test_empty_is_insufficient():
    assert summary([], 1e5)["note"] == "INSUFFICIENT DATA"


def test_basic():
    s = summary([100, -50, 200, -100], 10000)
    assert s["net_pnl"] == 150 and s["expectancy"] == 37.5
    assert s["profit_factor"] == pytest.approx(300 / 150)
    assert s["win_rate"] == 0.5


def test_drawdown():
    assert max_drawdown([100, 120, 90, 130, 80]) == 50
    s = summary([-10, -10], 100)
    assert s["max_dd_pct"] == pytest.approx(20)
    assert summary([5], 100)["profit_factor"] == math.inf
