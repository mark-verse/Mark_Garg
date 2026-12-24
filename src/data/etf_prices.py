"""Raw daily prices of exchange-traded funds from the official NSE bulletins (data/raw/nse_pr/pd), one row per fund and day. python -m src.data.etf_prices
Writes data/raw/etf_daily.csv (not committed; rebuilt from the bulletins). Prices are as traded: splits and dividends are handled by the reader, not here."""
import csv, glob, os, re, sys
from multiprocessing import Pool
OUT, PD = "data/raw/etf_daily.csv", "data/raw/nse_pr/pd"
WANT = re.compile(r"^(NIFTYBEES|JUNIORBEES|GOLDBEES|SILVERBEES|MOMOMENTUM|MOMENTUM|HDFCMOMENT|ICICIMOM30|MOM30IETF|CASHIETF|SBILIQETF|ELIQUID|ICICILIQ|KOTAKLIQ|HDFCLIQUID|ABSLLIQUID|AONELIQUID|GROWWLIQID|LIQGRWBEES|LIQUID[A-Z0-9]*)$")


def num(x):
    try: return float(x)
    except ValueError: return 0.0


def day(f):
    d = os.path.basename(f)[:10]; out = []
    for r in csv.reader(open(f, errors="replace")):
        if len(r) > 13 and r[1].strip() == "EQ" and WANT.match(r[2].strip()): out.append((d, r[2].strip(), r[3].strip(), *(num(r[i]) for i in (4, 5, 6, 7, 8, 9))))
    return out


def build():
    with Pool(4) as p: rows = [x for o in p.imap(day, sorted(glob.glob(f"{PD}/*.txt")), chunksize=60) for x in o]
    with open(OUT, "w", newline="") as h: w = csv.writer(h); w.writerow("date symbol name prev open high low close value".split()); w.writerows(rows)
    return rows


if __name__ == "__main__": print(len(build()), "rows ->", OUT)
