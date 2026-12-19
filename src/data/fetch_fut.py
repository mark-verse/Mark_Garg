"""Download NSE F&O bhavcopy and keep ONLY futures rows (stock STF + index IDF), all expiries.
Saved as data/raw/fo_fut/YYYYMMDD.csv.gz (gitignored). Failures logged. 
Usage: python -m src.data.fetch_fut 2024-11-21 2026-12-18 [workers]"""
import csv, datetime as dt, gzip, pathlib, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from src.data import bhavcopy as b

OUT = pathlib.Path("data/raw/fo_fut")
COLS = ["TradDt", "FinInstrmTp", "TckrSymb", "XpryDt", "OpnPric", "HghPric", "LwPric", "ClsPric", "SttlmPric",
        "PrvsClsgPric", "UndrlygPric", "OpnIntrst", "TtlTradgVol", "TtlTrfVal", "NewBrdLotQty"]


def one(d: dt.date) -> str:
    out = OUT / f"{d:%Y%m%d}.csv.gz"
    if out.exists():
        return f"{d},cached,"
    for attempt in range(3):
        try:
            req = urllib.request.Request(b.url_for(d), headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=60).read(); break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return f"{d},fail,404"
            time.sleep(2 * (attempt + 1))
        except Exception:
            time.sleep(2 * (attempt + 1))
    else:
        return f"{d},fail,gave_up"
    return write_day(b.parse(data), d)


def write_day(rows: list[dict], d: dt.date) -> str:
    """Pure writer (no network): used by one() and by src.data.sync."""
    out = OUT / f"{d:%Y%m%d}.csv.gz"
    keep = [[r[c] for c in COLS] for r in rows if r["FinInstrmTp"] in ("STF", "IDF")]
    with gzip.open(out, "wt", newline="") as f:
        w = csv.writer(f); w.writerow(COLS); w.writerows(keep)
    return f"{d},ok,{len(keep)}"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    a, z = dt.date.fromisoformat(sys.argv[1]), dt.date.fromisoformat(sys.argv[2])
    nw = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    days = [a + dt.timedelta(n) for n in range((z - a).days + 1) if (a + dt.timedelta(n)).weekday() < 5]
    with ThreadPoolExecutor(nw) as ex, open(OUT / "fetch_log.csv", "a") as log:
        for line in ex.map(one, days):
            log.write(line + "\n"); log.flush()
