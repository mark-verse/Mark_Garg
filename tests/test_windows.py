from src.core.windows import partition


def t(e, x): return dict(entry=e, expiry=x)


def test_incident_d003_straddling_trade_belongs_to_neither_window_and_is_listed():
    p = partition([t("2025-12-24", "2025-12-30"), t("2025-12-31", "2026-01-06"), t("2026-01-07", "2026-01-13")], "2025-12-31", "2026-12-18")
    assert [x["entry"] for x in p["is"]] == ["2025-12-24"] and [x["entry"] for x in p["oos"]] == ["2026-01-07"] and [x["entry"] for x in p["straddling"]] == ["2025-12-31"]


def test_unsettled_trade_is_neither_win_nor_loss():
    p = partition([t("2026-12-16", "2026-12-22")], "2025-12-31", "2026-12-18"); assert len(p["unsettled"]) == 1 and not p["oos"]
