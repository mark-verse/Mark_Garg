"""python -m src.data.sync  — bring every raw store up to date with the calendar, downloading ONLY what is missing.
One download per day feeds all F&O stores (identical filtering via each module's write_day). Host fallback, timeouts and
retries come from config/dependencies.yaml. Output is a standard Report; a day that could not be fetched is an UNKNOWN
check, never silently dropped (D-005, D-006, D-011)."""
from __future__ import annotations
import datetime as dt, os, sys, tempfile
from src.core import deps, net
from src.core.clock import ist_now
from src.core.report import dumps, make_report, EXIT_CODE
from src.core.tri import Check, Tri
from src.data import bhavcopy as b, calendar as cal, fetch_all, fetch_fut, fetch_history

STORES = {  # name -> (path template, writer or None for 'index file')
    "fo_idx": "data/raw/fo_idx/{ymd}.csv", "fo_all": "data/raw/fo_all/{ymd}.csv.gz",
    "fo_fut": "data/raw/fo_fut/{ymd}.csv.gz", "ind": "data/raw/ind/{ymd}.csv"}
WRITERS = {"fo_idx": fetch_history.write_day, "fo_all": fetch_all.write_day, "fo_fut": fetch_fut.write_day}


def missing(day: dt.date) -> list[str]:
    return [s for s, t in STORES.items() if not os.path.exists(t.format(ymd=day.strftime("%Y%m%d")))]


def sync_day(day: dt.date, miss: list[str], probe=net.probe) -> list[Check]:
    out, ymd = [], day.strftime("%Y%m%d")
    fo_dep, ind_dep = deps.get("nse_fo_bhavcopy"), deps.get("nse_index_files")
    if any(m != "ind" for m in miss):
        with tempfile.TemporaryDirectory() as td:
            dst = os.path.join(td, "fo.zip")
            p = probe(fo_dep["path"].format(yyyymmdd=ymd), fo_dep["hosts"], timeout=fo_dep["timeout_s"],
                      retries=fo_dep["retries"], dst=dst, min_bytes=1000)
            if p.state == "PRESENT":
                rows = b.parse(open(dst, "rb").read())
                for s in (m for m in miss if m in WRITERS):
                    try: WRITERS[s](rows, day); out.append(Check(f"{day}:{s}", Tri.YES, f"written via {p.host}", case="D-006"))
                    except Exception as e: out.append(Check(f"{day}:{s}", Tri.UNKNOWN, f"parse/write failed: {e}", case="D-006"))
            else:
                for s in (m for m in miss if m in WRITERS):
                    out.append(Check(f"{day}:{s}", Tri.UNKNOWN, f"download {p.state} ({p.detail})", case="D-006"))
    if "ind" in miss:
        dst = STORES["ind"].format(ymd=ymd)
        p = probe(ind_dep["path"].format(ddmmyyyy=day.strftime("%d%m%Y")), ind_dep["hosts"], timeout=ind_dep["timeout_s"],
                  retries=ind_dep["retries"], dst=dst, min_bytes=500)
        out.append(Check(f"{day}:ind", Tri.YES if p.state == "PRESENT" else Tri.UNKNOWN,
                         f"{p.state} via {p.host}" if p.state == "PRESENT" else f"download {p.state} ({p.detail})", case="D-006"))
    return out


def run(today: dt.date, rows: dict | None = None, probe=net.probe) -> dict:
    rows = cal.read() if rows is None else rows
    checks, scanned = [], 0
    for k in sorted(rows):
        day = dt.date.fromisoformat(k)
        if rows[k]["state"] != "TRADING" or day > today: continue
        scanned += 1
        m = missing(day)
        if m: checks += sync_day(day, m, probe)
    unknown = sum(c.state is Tri.UNKNOWN for c in checks)
    status = "NOTHING_TO_DO" if not checks else ("DEGRADED" if unknown else "OK")
    return make_report("data_sync", status, f"{scanned} trading days scanned, {len(checks)} store-days attempted, {unknown} unresolved",
                       run_at=ist_now().isoformat(timespec="seconds"), data=dict(scanned=scanned, attempted=len(checks)),
                       checks=[c for c in checks if c.state is not Tri.YES] or checks[:0],
                       excluded=[f"calendar states other than TRADING are not synced ({sum(1 for r in rows.values() if r['state']=='UNKNOWN')} UNKNOWN days)"],
                       notify=["state/ALERTS.md"] if unknown else [])


if __name__ == "__main__":
    r = run(ist_now().date()); print(dumps(r)); sys.exit(EXIT_CODE[r["status"]])
