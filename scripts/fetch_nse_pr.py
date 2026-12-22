"""Fetch NSE daily 'PR' bulletins (official archive, public) and keep only: bc = corporate actions, bm = board meetings, pd = raw daily prices.
One folder per kind under data/raw/nse_pr/. Resumable; a missing day is logged as MISSING and never filled."""
import csv, datetime as dt, glob, io, os, sys, time, urllib.request, urllib.error, zipfile
from concurrent.futures import ThreadPoolExecutor
OUT = "data/raw/nse_pr"; UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36"}
URL = "https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{}.zip"


def days():
    s = set()
    for sym in ("ABB", "INFY", "LT", "ITC"):
        s |= {r[0][:10] for r in csv.reader(open(f"data/consolidated/{sym}.csv")) if r[0] != "ts"}
    return sorted(s)


def get(d):
    if all(os.path.exists(f"{OUT}/{k}/{d}.txt") for k in ("bc", "pd")): return d, "HAVE"
    for a in range(4):
        try:
            z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(URL.format(d[8:10] + d[5:7] + d[2:4]), headers=UA), timeout=60).read()))
            tag = d[8:10] + d[5:7] + d[2:4]
            tags = (tag, d[8:10] + d[5:7] + d[:4])           # inner files carry ddmmyy, or ddmmyyyy (seen from December 2026)
            if not any(os.path.basename(n).lower() == f"pd{x}.csv" for n in z.namelist() for x in tags): return d, "WRONG_DATE (archive file holds another day)"
            got = []
            for n in z.namelist():
                if not any(x in os.path.basename(n) for x in tags): continue
                k = os.path.basename(n).lower()[:2]
                if k in ("bc", "bm", "pd") and os.path.basename(n).lower()[2:3].isdigit():
                    open(f"{OUT}/{k}/{d}.txt", "wb").write(z.read(n)); got.append(k)
            time.sleep(0.3); return d, "OK " + ",".join(sorted(got))
        except urllib.error.HTTPError as e:
            if e.code == 404: return d, "MISSING 404"
            time.sleep(5 * (a + 1))
        except Exception as e: time.sleep(5 * (a + 1))
    return d, "ERROR"


if __name__ == "__main__":
    for k in ("bc", "bm", "pd"): os.makedirs(f"{OUT}/{k}", exist_ok=True)
    if len(sys.argv) == 3:                                   # explicit range: every weekday, holidays come back as MISSING 404
        a, b = (dt.date.fromisoformat(x) for x in sys.argv[1:]); D = [(a + dt.timedelta(i)).isoformat() for i in range((b - a).days + 1) if (a + dt.timedelta(i)).weekday() < 5]
    else: D = days()
    print(len(D), "trading days", D[0], D[-1], flush=True)
    with ThreadPoolExecutor(4) as ex, open(f"{OUT}/_log.txt", "a") as log:
        for i, (d, s) in enumerate(ex.map(get, D), 1):
            if s != "HAVE": log.write(f"{d} {s}\n"); log.flush()
            if s.startswith(("WRONG", "ERR")) or i % 200 == 0: print(i, d, s, flush=True)
    print("DONE")
