import pytest, yaml
from src.backtest.costs import charges

R = yaml.safe_load(open("config/costs.yaml"))


def test_option_sell_has_stt_no_stamp():
    c = charges("sell", "option", 100.0, 65, R)
    assert c["stt"] == pytest.approx(6500 * 0.0015)
    assert c["stamp"] == 0


def test_option_buy_has_stamp_no_stt():
    c = charges("buy", "option", 100.0, 65, R)
    assert c["stt"] == 0 and c["stamp"] == pytest.approx(6500 * 0.00003)


def test_gst_on_brokerage_exchange_sebi():
    c = charges("buy", "future", 25000.0, 65, R)
    assert c["gst"] == pytest.approx(0.18 * (c["brokerage"] + c["exchange"] + c["sebi"]))
    assert c["total"] == pytest.approx(sum(v for k, v in c.items() if k != "total"))


def test_bad_side():
    with pytest.raises(ValueError):
        charges("short", "option", 1, 1, R)
