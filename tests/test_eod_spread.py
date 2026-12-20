"""Unit tests use hand-made rows (test inputs, not market data)."""
import yaml, pytest
from src.backtest.eod_spread import run

R = yaml.safe_load(open("config/costs.yaml"))


def row(day, exp, k, px, spot, oi=1000):
    return dict(TradDt=day, XpryDt=exp, StrkPric=k, OptnTp="PE", FinInstrmTp="IDO", ClsPric=px,
                UndrlygPric=spot, NewBrdLotQty=65.0, OpnIntrst=oi)


def data(settle):
    return {
        "2026-01-06": [row("2026-01-06", "2026-01-06", 25000, 1, 25000)],
        "2026-01-07": [row("2026-01-07", "2026-01-13", 24500, 40, 25000), row("2026-01-07", "2026-01-13", 24400, 25, 25000)],
        "2026-01-13": [row("2026-01-13", "2026-01-13", 24500, 0.05, settle)],
    }


def test_expires_otm_keeps_credit():
    t, _ = run(data(25200), otm_pct=0.02, width=100, slippage_pct=0.0, rates=R)
    assert len(t) == 1 and t[0]["short"] == 24500 and t[0]["long"] == 24400
    assert t[0]["gross"] == pytest.approx(15 * 65)
    assert t[0]["net"] < t[0]["gross"]


def test_max_loss_when_through_both_strikes():
    t, _ = run(data(24000), otm_pct=0.02, width=100, slippage_pct=0.0, rates=R)
    assert t[0]["gross"] == pytest.approx((15 - 100) * 65)
    assert t[0]["R"] < -1 + 0.05  # about -1R plus costs


def test_slippage_reduces_credit():
    a, _ = run(data(25200), 0.02, 100, 0.0, R); b, _ = run(data(25200), 0.02, 100, 0.05, R)
    assert b[0]["credit"] < a[0]["credit"]


def _stop_data(spot_mid):
    d = data(25200)
    d["2026-01-08"] = [row("2026-01-08", "2026-01-13", 24500, 90, spot_mid), row("2026-01-08", "2026-01-13", 24400, 60, spot_mid)]
    return d


def test_spot_stop_exits_when_close_at_or_below_short_strike():
    t, _ = run(_stop_data(24490), 0.02, 100, 0.0, R, spot_stop=True)
    assert t[0]["reason"] == "spot_stop" and t[0]["exit"] == "2026-01-08"
    assert t[0]["gross"] == pytest.approx((15 - 30) * 65)   # buy back spread at 30, credit was 15


def test_spot_stop_not_triggered_when_above_short_strike():
    t, _ = run(_stop_data(24600), 0.02, 100, 0.0, R, spot_stop=True)
    assert t[0]["reason"] == "expiry"


def test_edge_filter_skips_when_vol_history_missing():
    t, sk = run(data(25200), 0.02, 100, 0.0, R, min_edge_ratio=1.0)
    assert t == [] and sk["insufficient_vol_history"] == 1


def test_defaults_reproduce_baseline():
    a, _ = run(data(25200), 0.02, 100, 0.05, R)
    b, _ = run(data(25200), 0.02, 100, 0.05, R, min_edge_ratio=None, spot_stop=False)
    assert a == b


def test_phantom_expiry_is_ignored_and_gate_unknown_means_no_trade():
    d = data(25200)
    # a far-dated contract listed under an old calendar leaves a date on which nothing ever expires
    d["2026-01-06"].append(row("2026-01-06", "2026-01-08", 24500, 30, 25000))
    t, _ = run(d, 0.02, 100, 0.0, R)
    assert len(t) == 1 and t[0]["expiry"] == "2026-01-13"
    t2, sk = run(d, 0.02, 100, 0.0, R, entry_gate={})
    assert t2 == [] and sk["gate_closed_or_unknown"] == 1


def test_mtm_stop_fires_when_buyback_reaches_mult_times_credit():
    # credit 15; on 01-08 buy-back = 90-60 = 30 >= 2*15 -> exits at the mark even though spot is above the short strike
    t, _ = run(_stop_data(24600), 0.02, 100, 0.0, R, mtm_stop_mult=2.0)
    assert t[0]["reason"] == "mtm_stop" and t[0]["exit"] == "2026-01-08"
    assert t[0]["gross"] == pytest.approx((15 - 30) * 65)


def test_mtm_stop_not_fired_below_threshold_and_default_off():
    t, _ = run(_stop_data(24600), 0.02, 100, 0.0, R, mtm_stop_mult=3.0)   # 30 < 45 -> held to expiry
    assert t[0]["reason"] == "expiry"
    t2, _ = run(_stop_data(24600), 0.02, 100, 0.0, R)
    assert t2[0]["reason"] == "expiry"


def test_mtm_stop_missing_marks_are_counted_not_guessed():
    d = _stop_data(24600); d["2026-01-08"] = [row("2026-01-08", "2026-01-13", 24500, 90, 24600)]   # long leg has no close
    t, sk = run(d, 0.02, 100, 0.0, R, mtm_stop_mult=2.0)
    assert t[0]["reason"] == "expiry" and sk["mtm_marks_missing"] == 1
