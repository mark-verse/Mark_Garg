"""NSE Indices press releases (index changes) from NSE's official archive: ind_prsDDMMYYYY.pdf, one address per calendar day. -> data/raw/index_prs/. A day without a file answers 404; anything else is retried and reported.
  python -m src.data.fetch_index_prs 2015-01-01 2026-12-22          # one file per day
  python -m src.data.fetch_index_prs 2015-01-01 2026-12-22 more     # second, third.. file (_1 to _4) of the same day, for days that have one"""
import datetime as dt, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
OUT = "data/raw/index_prs"; URL = "https://nsearchives.nseindia.com/content/indices/ind_prs{}.pdf"


def one(d, suf=""):
    p = f"{OUT}/{d}{suf}.pdf"
    if os.path.exists(p): return d, "have"
    for i in range(4):
        try:
            b = urllib.request.urlopen(urllib.request.Request(URL.format(d.strftime("%d%m%Y") + suf), headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
            if b[:4] != b"%PDF": return d, "not a pdf"
            open(p, "wb").write(b); return d, "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404: return d, "404"
            why = f"HTTP {e.code}"
        except Exception as e: why = type(e).__name__
        time.sleep(1 + 2 * i)
    return d, why


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); a, z = map(dt.date.fromisoformat, sys.argv[1:3]); D = [a + dt.timedelta(i) for i in range((z - a).days + 1)]
    more = len(sys.argv) > 3; J = [(d, f"_{k}") for d in D for k in range(1, 5) if os.path.exists(f"{OUT}/{d}.pdf")] if more else [(d, "") for d in D]
    with ThreadPoolExecutor(6) as ex: R = list(ex.map(lambda j: one(*j), J))
    c = {}; [c.__setitem__(w, c.get(w, 0) + 1) for _, w in R]; print(c, "problems:", [(str(d), w) for d, w in R if w not in ("ok", "have", "404")])
