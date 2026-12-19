"""Download NSE F&O bhavcopies for a date range, keep only index rows (NIFTY/BANKNIFTY
options+futures) as compact CSV in data/raw/fo_idx/. Stops itself at the IST cutoff.
Usage: python -m src.data.fetch_history 2024-11-21 2026-12-15 [HHMM_cutoff]"""
import csv, datetime as dt, pathlib, sys, time, zoneinfo
from src.data import bhavcopy as b

OUT = pathlib.Path("data/raw/fo_idx")
KEEP = {"NIFTY", "BANKNIFTY"}
IST = zoneinfo.ZoneInfo("Asia/Kolkata")


def write_day(parsed: list[dict], d: dt.date) -> str:
    """Pure writer (no network): used by main() and by src.data.sync so all paths filter identically."""
    rows = [r for r in parsed if r["TckrSymb"] in KEEP and r["FinInstrmTp"] in ("IDO", "IDF")]
    if not rows:
        raise ValueError(f"{d}: no NIFTY/BANKNIFTY rows (refusing to write an empty day)")   # empty != holiday
    with open(OUT / f"{d:%Y%m%d}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    return f"{d},ok,{len(rows)}"


def main(a: str, z: str, cutoff: str = "1919") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d, end = dt.date.fromisoformat(a), dt.date.fromisoformat(z)
    log = open(OUT / "fetch_log.csv", "a")
    while d <= end:
        if dt.datetime.now(IST).strftime("%H%M") >= cutoff:
            print("cutoff reached at", d); break
        out = OUT / f"{d:%Y%m%d}.csv"
        if d.weekday() < 5 and not out.exists():
            import urllib.request
            req = urllib.request.Request(b.url_for(d), headers={"User-Agent": "Mozilla/5.0"})
            try:
                data = urllib.request.urlopen(req, timeout=30).read()
                log.write(write_day(b.parse(data), d) + "\n")
            except Exception as e:  # 404 on holidays; recorded, not hidden
                log.write(f"{d},fail,{type(e).__name__}:{getattr(e,'code','')}\n")
            log.flush(); time.sleep(0.5)
        d += dt.timedelta(days=1)


if __name__ == "__main__":
    main(*sys.argv[1:])
