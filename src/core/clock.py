"""IST clock + trading phase (PROMPT.md §5/§6). The system clock is an external input: it is only trusted
as tz-aware; a naive datetime is rejected, not guessed."""
from __future__ import annotations
from datetime import datetime, time
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def ist_now() -> datetime: return datetime.now(IST)


def to_ist(dt: datetime) -> datetime:
    if dt.tzinfo is None: raise ValueError("naive datetime: refusing to guess a timezone")
    return dt.astimezone(IST)


def phase(dt: datetime) -> str:
    """PRE_MARKET 08:30-09:14, OPENING_NO_ENTRY 09:15-09:19, ENTRY_WINDOW 09:20-14:44, NO_NEW_ENTRY 14:45-15:14,
    CLOSING 15:15-15:29 (flat by 15:15), CLOSE_OUT 15:30-16:29, REVIEW 16:30-19:28, SHUTDOWN >=19:29, else OFF_HOURS."""
    t = to_ist(dt).time()
    for lo, hi, name in ((time(8, 30), time(9, 15), "PRE_MARKET"), (time(9, 15), time(9, 20), "OPENING_NO_ENTRY"),
                         (time(9, 20), time(14, 45), "ENTRY_WINDOW"), (time(14, 45), time(15, 15), "NO_NEW_ENTRY"),
                         (time(15, 15), time(15, 30), "CLOSING"), (time(15, 30), time(16, 30), "CLOSE_OUT"),
                         (time(16, 30), time(19, 29), "REVIEW")):
        if lo <= t < hi: return name
    return "SHUTDOWN" if t >= time(19, 29) else "OFF_HOURS"
