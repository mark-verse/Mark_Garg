"""Trading-day calendar built from EVIDENCE, with UNKNOWN as a real state.
A day is TRADING only if F&O bhavcopy AND the index close file both exist; CLOSED only if both are absent AND the
date is old enough for publication; anything else (one source disagrees, host error, too recent, future) is UNKNOWN.
Incidents (D-005): 29 weekday 404s were assumed to be holidays on one source; weekend special sessions
(Sat 2025-02-01 Budget, Sun 2026-02-01 Budget, Sun 2026-11-08 Muhurat) were never fetched because only weekdays
were looked at. Delta rule (D-011): confirmed days (TRADING/CLOSED) are never re-probed; UNKNOWN/missing always are."""
from __future__ import annotations
import csv, datetime as dt, os
from concurrent.futures import ThreadPoolExecutor
from typing import Callable
from src.core.net import Probe

FIELDS = ["date", "state", "fo", "ind", "probed_at", "note"]
LAG_DAYS = 1   # GUESS (param closure_lag_days): evidence only that 2026-12-18's files were up by ~00:18 IST next day


def classify(fo: str, ind: str, day: dt.date, today: dt.date, lag_days: int = LAG_DAYS) -> tuple[str, str]:
    if day > today: return "UNKNOWN", "future date"
    if "UNKNOWN" in (fo, ind): return "UNKNOWN", f"a source gave no usable answer (fo={fo}, ind={ind})"
    if fo == "PRESENT" and ind == "PRESENT": return "TRADING", "both sources present"
    if fo == "ABSENT" and ind == "ABSENT":
        if (today - day).days >= lag_days: return "CLOSED", "both sources absent"
        return "UNKNOWN", "both absent but too recent: files may not be published yet"
    return "UNKNOWN", f"sources disagree (fo={fo}, ind={ind})"


def read(path: str = "data/ref/holidays.csv") -> dict[str, dict]:
    if not os.path.exists(path): return {}
    return {r["date"]: r for r in csv.DictReader(open(path))}


def write(rows: dict[str, dict], path: str = "data/ref/holidays.csv") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader()
        for k in sorted(rows): w.writerow({c: rows[k].get(c, "") for c in FIELDS})
    os.replace(tmp, path)       # atomic: a crash mid-write never leaves a half calendar


def state_of(day: dt.date, rows: dict[str, dict]) -> str:
    """Missing from the calendar is UNKNOWN, not 'closed' and not 'trading'."""
    return rows.get(day.isoformat(), {}).get("state", "UNKNOWN")


def build(start: dt.date, end: dt.date, today: dt.date, probe_fn: Callable[[str, dt.date], Probe],
          local_has: Callable[[str, dt.date], bool], existing: dict[str, dict], workers: int = 4,
          now_iso: str = "") -> tuple[dict[str, dict], dict]:
    rows = dict(existing); todo = []
    for n in range((end - start).days + 1):
        d = start + dt.timedelta(n); k = d.isoformat()
        if rows.get(k, {}).get("state") in ("TRADING", "CLOSED"): continue          # delta: confirmed => skip
        todo.append(d)

    def one(d: dt.date) -> dict:
        res = {}
        for kind in ("fo", "ind"):
            res[kind] = "PRESENT" if local_has(kind, d) else probe_fn(kind, d).state
        st, note = classify(res["fo"], res["ind"], d, today)
        return dict(date=d.isoformat(), state=st, fo=res["fo"], ind=res["ind"], probed_at=now_iso, note=note)

    with ThreadPoolExecutor(workers) as ex:
        for r in ex.map(one, todo): rows[r["date"]] = r
    return rows, dict(probed=len(todo), skipped_confirmed=(end - start).days + 1 - len(todo))
