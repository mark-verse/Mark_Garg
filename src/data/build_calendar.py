"""python -m src.data.build_calendar 2024-11-21 2026-12-19 [workers]  -> data/ref/holidays.csv (every calendar day, weekends too)."""
import datetime as dt, sys
from src.core import deps, net
from src.core.clock import ist_now
from src.data import calendar as cal

LOCAL = {"fo": "data/raw/fo_fut/{ymd}.csv.gz", "ind": "data/raw/ind/{ymd}.csv"}
DEP = {"fo": "nse_fo_bhavcopy", "ind": "nse_index_files"}


def local_has(kind: str, d: dt.date) -> bool:
    import os
    return os.path.exists(LOCAL[kind].format(ymd=d.strftime("%Y%m%d")))


def probe_fn(kind: str, d: dt.date) -> net.Probe:
    dep = deps.get(DEP[kind])
    path = dep["path"].format(yyyymmdd=d.strftime("%Y%m%d"), ddmmyyyy=d.strftime("%d%m%Y"))
    return net.probe(path, dep["hosts"], timeout=dep["timeout_s"], retries=dep["retries"])


if __name__ == "__main__":
    a, z = dt.date.fromisoformat(sys.argv[1]), dt.date.fromisoformat(sys.argv[2])
    nw = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    now = ist_now()
    rows, info = cal.build(a, z, now.date(), probe_fn, local_has, cal.read(), nw, now.isoformat(timespec="seconds"))
    cal.write(rows)
    from collections import Counter
    print(info, dict(Counter(r["state"] for r in rows.values())))
