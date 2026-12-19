"""Calendar from evidence (D-005). Cases are the real situations seen: weekday 404s, weekend special sessions, same-day files."""
import datetime as dt
from src.core.net import Probe
from src.data import calendar as cal

T = dt.date(2026, 12, 19)


def test_incident_weekday_both_absent_is_closed():
    assert cal.classify("ABSENT", "ABSENT", dt.date(2026, 3, 3), T)[0] == "CLOSED"       # Holi 2026: 404 on both NSE files


def test_incident_one_source_only_is_unknown_not_holiday():
    assert cal.classify("ABSENT", "PRESENT", dt.date(2026, 3, 3), T)[0] == "UNKNOWN"
    assert cal.classify("PRESENT", "ABSENT", dt.date(2026, 3, 3), T)[0] == "UNKNOWN"


def test_incident_weekend_special_session_is_trading():
    assert cal.classify("PRESENT", "PRESENT", dt.date(2026, 11, 8), T)[0] == "TRADING"    # Sunday Muhurat session


def test_host_error_is_unknown():
    assert cal.classify("UNKNOWN", "ABSENT", dt.date(2026, 3, 3), T)[0] == "UNKNOWN"


def test_too_recent_absence_is_unknown_not_closed():
    assert cal.classify("ABSENT", "ABSENT", T, T)[0] == "UNKNOWN"
    assert cal.classify("ABSENT", "ABSENT", dt.date(2026, 12, 18), T)[0] == "CLOSED"


def test_future_is_unknown():
    assert cal.classify("PRESENT", "PRESENT", dt.date(2026, 12, 25), T)[0] == "UNKNOWN"


def test_missing_from_calendar_is_unknown():
    assert cal.state_of(dt.date(2030, 1, 1), {}) == "UNKNOWN"


def test_delta_confirmed_days_are_never_reprobed_unknown_are():
    probed = []
    def pf(kind, d): probed.append((kind, d)); return Probe("PRESENT", 200, "h", "", 1)
    existing = {"2026-12-14": dict(date="2026-12-14", state="TRADING"), "2026-12-15": dict(date="2026-12-15", state="CLOSED"),
                "2026-12-16": dict(date="2026-12-16", state="UNKNOWN")}
    rows, info = cal.build(dt.date(2026, 12, 14), dt.date(2026, 12, 17), T, pf, lambda k, d: False, existing, workers=1)
    assert {d.isoformat() for _, d in probed} == {"2026-12-16", "2026-12-17"} and info["skipped_confirmed"] == 2
    assert rows["2026-12-16"]["state"] == "TRADING"


def test_write_is_atomic_and_roundtrips(tmp_path):
    p = str(tmp_path / "ref" / "h.csv"); cal.write({"2026-01-01": dict(date="2026-01-01", state="CLOSED", fo="ABSENT", ind="ABSENT")}, p)
    assert cal.read(p)["2026-01-01"]["state"] == "CLOSED" and not (tmp_path / "ref" / "h.csv.tmp").exists()


def test_one_source_present_other_unknown_is_unknown_not_trading():
    """Found by mutation check: a single PRESENT source plus an unreachable one must not be TRADING (D-005, single weak signal)."""
    import datetime as dt
    from src.data.calendar import classify
    d, today = dt.date(2026, 12, 1), dt.date(2026, 12, 20)
    for fo, ind in (("PRESENT", "UNKNOWN"), ("UNKNOWN", "PRESENT"), ("ABSENT", "UNKNOWN"), ("UNKNOWN", "ABSENT")):
        assert classify(fo, ind, d, today)[0] == "UNKNOWN", (fo, ind)
