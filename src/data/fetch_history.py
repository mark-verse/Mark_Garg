"""Download NSE F&O bhavcopies for a date range, keep only index rows (NIFTY/BANKNIFTY
options+futures) as compact CSV in data/raw/fo_idx/. Stops itself at the IST cutoff.
Usage: python -m src.data.fetch_history 2024-11-21 2026-12-15 [HHMM_cutoff]"""
import csv, datetime as dt, pathlib, sys, time, zoneinfo
from src.data import bhavcopy as b

OUT = pathlib.Path("data/raw/fo_idx")
KEEP = {"NIFTY", "BANKNIFTY"}
IST = zoneinfo.ZoneInfo("Asia/Kolkata")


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
                rows = [r for r in b.parse(data) if r["TckrSymb"] in KEEP and r["FinInstrmTp"] in ("IDO", "IDF")]
                with open(out, "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
                log.write(f"{d},ok,{len(rows)}\n")
            except Exception as e:  # 404 on holidays; recorded, not hidden
                log.write(f"{d},fail,{type(e).__name__}:{getattr(e,'code','')}\n")
            log.flush(); time.sleep(0.5)
        d += dt.timedelta(days=1)


if __name__ == "__main__":
    main(*sys.argv[1:])
