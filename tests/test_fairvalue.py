import pytest
from src.backtest.fairvalue import put_b76, put_spread_fair, realised_vol


def test_atm_put_matches_closed_form():
    # F=K=100, sigma=.2, T=1, r=0: put = F*(2N(sigma/2)-1) = 7.9656
    assert put_b76(100, 100, 0.2, 1.0) == pytest.approx(7.9656, abs=1e-3)


def test_spread_between_zero_and_width_and_monotone():
    a = put_spread_fair(100, 95, 90, 0.2, 0.1)
    b = put_spread_fair(100, 95, 90, 0.4, 0.1)
    assert 0 < a < b < 5


def test_expired_is_intrinsic():
    assert put_spread_fair(90, 95, 85, 0.2, 0.0) == pytest.approx(5.0)


def test_realised_vol_needs_enough_data():
    assert realised_vol([100, 101], 5) is None
    flat = realised_vol([100.0] * 10, 5)
    assert flat == 0.0
    v = realised_vol([100, 101, 100, 101, 100, 101], 5)
    assert v > 0
