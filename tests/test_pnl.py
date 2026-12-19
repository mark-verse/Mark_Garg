"""Reporting: unknown is not zero (D-002). Synthetic rows."""
import datetime as dt
from src.analytics import pnl


def cal_rows(): return {d: dict(date=d, state="TRADING") for d in ("2026-12-14", "2026-12-15", "2026-12-16")}


def test_day_without_run_record_is_not_run_and_dash_not_zero():
    runs = [dict(date="2026-12-14", status="NOTHING_TO_DO", source="runner", trades_placed=0), dict(date="2026-12-16", status="OK", source="runner", trades_placed=0)]
    days = {d["date"]: d for d in pnl.summarise([], runs, cal_rows(), dt.date(2026, 12, 16))}
    assert days["2026-12-15"]["status"] == "NOT_RUN" and days["2026-12-15"]["closed_net"] is None
    assert days["2026-12-14"]["closed_net"] == 0.0 and days["2026-12-14"]["trades"] == 0
    assert "| 2026-12-15 | NOT_RUN |  | — | — | — |" in pnl.render_summary(list(days.values()), pnl.stats([]))


def test_no_closed_trades_gives_na_not_zero_percent():
    s = pnl.stats([]); assert s["closed_trades"] == 0 and "n/a" in s["note"] and "win_rate" not in s


def test_losses_only_gives_profit_factor_zero_not_na():
    j = [dict(trade_id="A-X", net_pnl="-500", date="2026-12-15"), dict(trade_id="B-X", net_pnl="-300", date="2026-12-15")]
    s = pnl.stats(j); assert s["net"] == -800 and s["worst_trade"] == -500 and s["profit_factor"] == 0.0 and s["max_drawdown"] == 800   # PF 0 is a result, not "undefined"


def test_daily_report_for_missing_run_says_unknown():
    assert "NOT_RUN" in pnl.render_daily("2026-12-15", None, []) and "unknown (not zero)" in pnl.render_daily("2026-12-15", None, [])


def test_pnl_is_booked_on_the_close_date_and_cumulates():
    j = [dict(trade_id="A-X", net_pnl="200", date="2026-12-15"), dict(trade_id="A", net_pnl="", date="2026-12-14")]
    runs = [dict(date="2026-12-14", status="OK", source="runner", trades_placed=1), dict(date="2026-12-15", status="OK", source="runner", trades_placed=0)]
    d = pnl.summarise(j, runs, cal_rows(), dt.date(2026, 12, 15)); assert [x["cum"] for x in d] == [0.0, 200.0]


def test_no_losses_profit_factor_is_undefined_none_not_a_huge_number():
    assert pnl.stats([dict(trade_id="A-X", net_pnl="100", date="d")])["profit_factor"] is None
