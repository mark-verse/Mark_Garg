"""NSE surveillance (ASM/GSM) and circuit-band lists AS PUBLISHED on each day. python -m src.data.watchlists FROM TO
Kept per day in data/raw/watch/<date>.csv: symbol, band, gsm, long-term ASM, short-term ASM ('' = the exchange has no file for that day at this address; '100' = not on the list)."""
import csv, glob, io, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
OUT, B = "data/raw/watch", "https://nsearchives.nseindia.com/content/"; UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36"}


def _rows(u):
    for a in range(4):
        try: return list(csv.reader(io.StringIO(urllib.request.urlopen(urllib.request.Request(B + u, headers=UA), timeout=40).read().decode(errors="replace"))))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 * (a + 1))
        except Exception: time.sleep(2 * (a + 1))
    raise OSError("download failed: " + u)


def fetch(d, asm=True):
    f = f"{OUT}/{d}.csv"
    if os.path.exists(f): return d, "HAVE"
    y, m, x = d.split("-")
    try: s, g = _rows(f"equities/sec_list_{x}{m}{y}.csv"), _rows(f"cm/REG1_IND{x}{m}{y[2:]}.csv") if asm else None
    except OSError as e: return d, f"ERROR {e}"
    if s is None and g is None: return d, "MISSING"
    q = {}
    for r in s or []:
        if len(r) > 3 and r[1].strip() in ("EQ", "BE"): q[r[0].strip()] = [r[3].strip(), "", "", ""]
    if g:
        h = [c.strip().upper() for c in g[0]]; ix = [next(i for i, c in enumerate(h) if c.startswith(k)) for k in ("GSM", ("LONG_TERM_ADD", "LTASM"), ("SHORT_TERM_ADD", "STASM"))]
        for r in g[1:]:
            if len(r) > max(ix) and r[4].strip() in ("EQ", "BE"): q.setdefault(r[1].strip(), ["", "", "", ""])[1:] = [r[i].strip() for i in ix]
    os.makedirs(OUT, exist_ok=True)
    with open(f + ".tmp", "w", newline="") as o: csv.writer(o).writerows([k, *v] for k, v in sorted(q.items()))
    os.replace(f + ".tmp", f); return d, ("bands " if s else "") + ("asm" if g else "")


if __name__ == "__main__":
    a, b = sys.argv[1:3]; D = [os.path.basename(f)[:10] for f in sorted(glob.glob("data/raw/nse_pr/pd/*.txt"))]; D = [d for d in D if a <= d <= b]
    with ThreadPoolExecutor(8) as ex: R = list(ex.map(lambda d: fetch(d, d >= "2024-06-01"), D))
    n = {}
    for d, s in R: n.setdefault(s if s[:5] != "ERROR" else "ERROR", []).append(d)
    print({k: (len(v), v[0], v[-1]) for k, v in n.items()})
