"""NIFTY option closes per day from NSE's official F&O bulletins, both file formats, contracts up to 45 days out. -> data/raw/opt_nifty/<date>.csv (expiry,strike,type,close,contracts,oi)
  python -m src.data.fetch_opt_nifty 2019-02-11 2024-11-20      # downloads; later days are converted from data/raw/fo_idx by `local`"""
import csv, datetime as dt, io, os, sys, urllib.error, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
OUT, NEW = "data/raw/opt_nifty", "2024-07-08"


def url(d):
    x = dt.date.fromisoformat(d); m = x.strftime("%b").upper()
    return f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{x:%Y%m%d}_F_0000.csv.zip" if d >= NEW else f"https://nsearchives.nseindia.com/content/historical/DERIVATIVES/{x.year}/{m}/fo{x:%d}{m}{x.year}bhav.csv.zip"


def rows(f, d):
    out = []; far = (dt.date.fromisoformat(d) + dt.timedelta(45)).isoformat()
    for r in csv.DictReader(f):
        if "INSTRUMENT" in r:
            if r["INSTRUMENT"] != "OPTIDX" or r["SYMBOL"].strip() != "NIFTY": continue
            if dt.datetime.strptime(r["TIMESTAMP"].strip().title(), "%d-%b-%Y").date().isoformat() != d: raise ValueError(f"file for {d} is dated {r['TIMESTAMP']}")
            x = (dt.datetime.strptime(r["EXPIRY_DT"].strip().title(), "%d-%b-%Y").date().isoformat(), float(r["STRIKE_PR"]), r["OPTION_TYP"].strip(), float(r["CLOSE"]), int(float(r["CONTRACTS"])), int(float(r["OPEN_INT"])))
        else:
            if r["FinInstrmTp"] != "IDO" or r["TckrSymb"] != "NIFTY": continue
            if r["TradDt"] != d: raise ValueError(f"file for {d} is dated {r['TradDt']}")
            g = lambda k: float(r[k] or 0); x = (r["XpryDt"], g("StrkPric"), r["OptnTp"], g("ClsPric"), int(g("TtlTradgVol")), int(g("OpnIntrst")))
        if x[0] <= far: out.append(x)
    return out


def save(d, R):
    if not R: raise ValueError(f"{d}: no NIFTY options")
    with open(f"{OUT}/{d}.csv", "w", newline="") as f: csv.writer(f).writerows(sorted(R))


def one(d):
    if os.path.exists(f"{OUT}/{d}.csv"): return d, "have"
    for i in range(4):
        try: b = urllib.request.urlopen(urllib.request.Request(url(d), headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read(); z = zipfile.ZipFile(io.BytesIO(b)); save(d, rows(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8"), d)); return d, "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404: return d, "404"
            why = str(e)
        except Exception as e: why = f"{type(e).__name__}: {e}"
    return d, why


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[1] == "local":
        for f in sorted(os.listdir("data/raw/fo_idx")):
            if f[0] == "2": d = f"{f[:4]}-{f[4:6]}-{f[6:8]}"; save(d, rows(open(f"data/raw/fo_idx/{f}"), d))
    else:
        D = [str(x) for x in np.load("data/raw/daily_panel_full.npz")["dates"] if sys.argv[1] <= str(x) <= sys.argv[2]]
        with ThreadPoolExecutor(8) as ex: R = list(ex.map(one, D))
        print(len(D), "sessions |", {k: sum(r[1] == k for r in R) for k in ("ok", "have", "404")}, "| problems:", [r for r in R if r[1] not in ("ok", "have")])
