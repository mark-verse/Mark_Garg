"""NSE F&O UDiFF bhavcopy (official EOD) downloader/parser.

EOD only: one row per contract per day (OHLC, close, settle, OI, volume, lot size).
No intraday bars and no bid/ask, so it does NOT meet the minute-level standard of
PROMPT.md §7. Backtests built on it must be labelled EOD-only.
"""
from __future__ import annotations
import csv, io, zipfile, datetime as dt, pathlib, urllib.request

URL = "https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d}_F_0000.csv.zip"
RAW = pathlib.Path("data/raw/fo_bhav")
NUM = {"StrkPric", "OpnPric", "HghPric", "LwPric", "ClsPric", "LastPric", "PrvsClsgPric",
       "UndrlygPric", "SttlmPric", "OpnIntrst", "ChngInOpnIntrst", "TtlTradgVol", "TtlTrfVal",
       "TtlNbOfTxsExctd", "NewBrdLotQty"}


def url_for(day: dt.date) -> str:
    return URL.format(d=day.strftime("%Y%m%d"))


def download(day: dt.date, dest: pathlib.Path = RAW) -> pathlib.Path | None:
    """Fetch one day's zip. Returns None if NSE has no file (holiday/weekend)."""
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / f"{day:%Y%m%d}.zip"
    if out.exists():
        return out
    req = urllib.request.Request(url_for(day), headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            out.write_bytes(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    return out


def parse(data: bytes) -> list[dict]:
    """Parse zip bytes into rows; numeric fields -> float (blank -> None)."""
    z = zipfile.ZipFile(io.BytesIO(data))
    rows = []
    with z.open(z.namelist()[0]) as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
            for k in NUM:
                v = (r.get(k) or "").strip()
                r[k] = float(v) if v else None
            rows.append(r)
    return rows


def index_options(rows: list[dict], symbol: str) -> list[dict]:
    return [r for r in rows if r["FinInstrmTp"] == "IDO" and r["TckrSymb"] == symbol]
