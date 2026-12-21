"""Download one-minute NSE equity bars from Angel One (read-only), resumable, never fills gaps.
Usage: python -m src.data.fetch_minutes [--symbols A,B] [--start 2021-01-01] [--end 2026-12-18] [--retry-errors]
Layout: data/raw/min1/<SYMBOL>/<window_start>.csv (ts,o,h,l,c,v) + data/raw/min1/_ledger.csv (one row per window attempt).
Window = 28 calendar days (<= 20 weekdays x 375 bars = 7,500 < the 8,000-record cap, so no silent truncation).
Ledger status: OK (rows>0) | EMPTY (API answered with no rows: UNKNOWN, e.g. not listed yet) | ERROR (could not tell). Delta rule (D-011): OK/EMPTY windows are never re-fetched."""
import argparse, csv, datetime as dt, os, sys, time
from src.data import angel

OUT = "data/raw/min1"; WIN_DAYS = 28
LEDGER = f"{OUT}/_ledger.csv"   # overwritten per shard in main(); done_set reads every _ledger*.csv
FIELDS = ["symbol", "window_start", "window_end", "status", "rows", "reason", "fetched_at"]


def windows(start: dt.date, end: dt.date):
    s = start
    while s <= end:
        yield s, min(s + dt.timedelta(days=WIN_DAYS - 1), end); s += dt.timedelta(days=WIN_DAYS)


def done_set(retry_errors: bool) -> set:
    import glob
    ok = {"OK", "EMPTY"} if retry_errors else {"OK", "EMPTY", "ERROR"}
    return {(r["symbol"], r["window_start"]) for p in glob.glob(f"{OUT}/_ledger*.csv") for r in csv.DictReader(open(p)) if r["status"] in ok}


def log_row(row: dict):
    new = not os.path.exists(LEDGER)
    with open(LEDGER, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new: w.writeheader()
        w.writerow(row)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--symbols", default=""); a.add_argument("--start", default="2021-01-01"); a.add_argument("--end", default="2026-12-18")
    a.add_argument("--retry-errors", action="store_true"); a.add_argument("--shard", default="0/1"); a.add_argument("--max-windows", type=int, default=0)
    x = a.parse_args()
    uni = list(csv.DictReader(open("data/ref/nifty100_universe.csv")))
    if x.symbols: uni = [u for u in uni if u["symbol"] in x.symbols.split(",")]
    global LEDGER
    i, k = map(int, x.shard.split("/")); uni = [u for j, u in enumerate(uni) if j % k == i]   # shard by symbol: no two workers share a file
    LEDGER = f"{OUT}/_ledger_{i}.csv" if k > 1 else LEDGER
    env = angel.load_env(); os.makedirs(OUT, exist_ok=True)
    lr = angel.login(env)
    if not lr.ok: print("LOGIN FAILED:", lr.reason); sys.exit(2)
    jwt, jwt_at, skip, n = lr.data, time.time(), done_set(x.retry_errors), 0
    for u in uni:
        os.makedirs(f"{OUT}/{u['symbol']}", exist_ok=True)
        for s, e in windows(dt.date.fromisoformat(x.start), dt.date.fromisoformat(x.end)):
            if (u["symbol"], s.isoformat()) in skip: continue
            if x.max_windows and n >= x.max_windows: print("max-windows reached"); return
            if time.time() - jwt_at > 3000:                       # tokens last until midnight; refresh hourly, GUESS
                r = angel.login(env); jwt, jwt_at = (r.data, time.time()) if r.ok else (jwt, jwt_at)
            for attempt in range(6):
                c = angel.candles(env, jwt, u["token"], "ONE_MINUTE", f"{s} 09:15", f"{e} 15:30")
                if c.ok: break
                if any(t in c.reason for t in ("rate", "403", "429", "Access denied")): time.sleep(65); continue   # throttled: wait, retry
                if "Token" in c.reason or "401" in c.reason:
                    r = angel.login(env); jwt, jwt_at = (r.data, time.time()) if r.ok else (jwt, jwt_at); continue
                break
            n += 1
            row = dict(symbol=u["symbol"], window_start=s.isoformat(), window_end=e.isoformat(), reason="", fetched_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
            if not c.ok:
                log_row({**row, "status": "ERROR", "rows": 0, "reason": c.reason[:120]}); print(u["symbol"], s, "ERROR", c.reason[:80], flush=True); continue
            rows = c.data or []
            if rows:
                tmp = f"{OUT}/{u['symbol']}/{s}.csv.tmp"
                with open(tmp, "w", newline="") as f:
                    w = csv.writer(f); w.writerows([[r[0], r[1], r[2], r[3], r[4], r[5]] for r in rows])
                os.replace(tmp, f"{OUT}/{u['symbol']}/{s}.csv")   # atomic: no half files
            log_row({**row, "status": "OK" if rows else "EMPTY", "rows": len(rows)})
            if n % 25 == 0: print(f"{u['symbol']} {s} rows={len(rows)} windows_done={n}", flush=True)
    print("DONE windows fetched this run:", n)


if __name__ == "__main__":
    main()
