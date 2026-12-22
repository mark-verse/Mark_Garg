#!/usr/bin/env python3
"""Pull 1-minute NSE candles for the NIFTY 100 from Angel One SmartAPI (READ-ONLY: login + historical candles; no order calls).
Run ONE copy only, on your own machine. Resumable: stop it (Ctrl+C) and start it again any time; finished windows are skipped.

Setup (once):
    pip install requests pyotp
    Create a file named .env next to this script with these four lines (your own values, never share or commit it):
        ANGEL_API_KEY=...
        ANGEL_CLIENT_CODE=...
        ANGEL_PASSWORD=...
        ANGEL_TOTP_SECRET=...
Run:
    python pull_nifty100_minutes.py                    # everything, 2021-01-01 .. 2026-12-18
    python pull_nifty100_minutes.py --symbols ABB,SBIN # only some stocks
    python pull_nifty100_minutes.py --retry-errors     # second pass for windows that failed
Output (folder minute_data/ next to the script):
    minute_data/<SYMBOL>.csv      one complete file per stock (timestamp,open,high,low,close,volume), written when all its windows are in
    minute_data/_windows/<SYMBOL>/<window_start>.csv   raw 28-day pieces (kept so a restart never refetches)
    minute_data/_ledger.csv       one line per attempt (OK / EMPTY / ERROR with the reason)
Notes: one stock at a time, about 1 request per 1.2 s, waits 70 s and retries when the API says "too many requests".
Prices may be unadjusted for splits/bonuses. The list is today's NIFTY 100 members (survivorship bias). Nothing is ever filled or invented."""
import argparse, csv, datetime as dt, glob, os, sys, time
import requests, pyotp

ROOT = "https://apiconnect.angelone.in"
LOGIN = "/rest/auth/angelbroking/user/v1/loginByPassword"
CANDLE = "/rest/secure/angelbroking/historical/v1/getCandleData"
GAP_S, WIN_DAYS, OUT = 1.2, 28, "minute_data"
HERE = os.path.dirname(os.path.abspath(__file__))
UNIVERSE = [
    ("ABB", "13"),
    ("ADANIENSOL", "10217"),
    ("ADANIENT", "25"),
    ("ADANIGREEN", "3563"),
    ("ADANIPORTS", "15083"),
    ("ADANIPOWER", "17388"),
    ("AMBUJACEM", "1270"),
    ("APOLLOHOSP", "157"),
    ("ASIANPAINT", "236"),
    ("DMART", "19913"),
    ("AXISBANK", "5900"),
    ("BSE", "19585"),
    ("BAJAJ-AUTO", "16669"),
    ("BAJFINANCE", "317"),
    ("BAJAJFINSV", "16675"),
    ("BAJAJHLDNG", "305"),
    ("BANKBARODA", "4668"),
    ("BEL", "383"),
    ("BPCL", "526"),
    ("BHARTIARTL", "10604"),
    ("BOSCHLTD", "2181"),
    ("BRITANNIA", "547"),
    ("CGPOWER", "760"),
    ("CANBK", "10794"),
    ("CHOLAFIN", "685"),
    ("CIPLA", "694"),
    ("COALINDIA", "20374"),
    ("CUMMINSIND", "1901"),
    ("DLF", "14732"),
    ("DIVISLAB", "10940"),
    ("DRREDDY", "881"),
    ("EICHERMOT", "910"),
    ("ETERNAL", "5097"),
    ("GAIL", "4717"),
    ("GODREJCP", "10099"),
    ("GRASIM", "1232"),
    ("HCLTECH", "7229"),
    ("HDFCAMC", "4244"),
    ("HDFCBANK", "1333"),
    ("HDFCLIFE", "467"),
    ("HINDALCO", "1363"),
    ("HAL", "2303"),
    ("HINDUNILVR", "1394"),
    ("HINDZINC", "1424"),
    ("POWERINDIA", "18457"),
    ("HYUNDAI", "25844"),
    ("ICICIBANK", "4963"),
    ("ITC", "1660"),
    ("IOC", "1624"),
    ("IRFC", "2029"),
    ("INFY", "1594"),
    ("INDIGO", "11195"),
    ("JSWSTEEL", "11723"),
    ("JINDALSTEL", "6733"),
    ("JIOFIN", "18143"),
    ("KOTAKBANK", "1922"),
    ("LTM", "17818"),
    ("LT", "11483"),
    ("M&M", "2031"),
    ("MARUTI", "10999"),
    ("MAXHEALTH", "22377"),
    ("MAZDOCK", "509"),
    ("MUTHOOTFIN", "23650"),
    ("NTPC", "11630"),
    ("NESTLEIND", "17963"),
    ("ONGC", "2475"),
    ("PIDILITIND", "2664"),
    ("POLYCAB", "9590"),
    ("PFC", "14299"),
    ("POWERGRID", "14977"),
    ("PNB", "10666"),
    ("RELIANCE", "2885"),
    ("SBILIFE", "21808"),
    ("MOTHERSON", "4204"),
    ("SHRIRAMFIN", "4306"),
    ("ENRIN", "756871"),
    ("SIEMENS", "3150"),
    ("SOLARINDS", "13332"),
    ("SBIN", "3045"),
    ("SUNPHARMA", "3351"),
    ("TVSMOTOR", "8479"),
    ("TATACAP", "759265"),
    ("TCS", "11536"),
    ("TATACONSUM", "3432"),
    ("TMCV", "759782"),
    ("TMPV", "3456"),
    ("TATAPOWER", "3426"),
    ("TATASTEEL", "3499"),
    ("TECHM", "13538"),
    ("TITAN", "3506"),
    ("TORNTPHARM", "3518"),
    ("TRENT", "1964"),
    ("ULTRACEMCO", "11532"),
    ("UNIONBANK", "10753"),
    ("VBL", "18921"),
    ("VAML", "750174"),
    ("VEDL", "3063"),
    ("IDEA", "14366"),
    ("WIPRO", "3787"),
    ("ZYDUSLIFE", "7929"),
]


def load_env():
    env = dict(os.environ)
    p = os.path.join(HERE, ".env")
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1); env[k.strip()] = v.strip()
    return env


def headers(key, jwt=None):
    h = {"Content-Type": "application/json", "Accept": "application/json", "X-UserType": "USER", "X-SourceID": "WEB",
         "X-ClientLocalIP": "127.0.0.1", "X-ClientPublicIP": "127.0.0.1", "X-MACAddress": "00:00:00:00:00:00", "X-PrivateKey": key}
    if jwt: h["Authorization"] = "Bearer " + jwt
    return h


_last = [0.0]
def post(path, body, hdr):
    """Returns (ok, data_or_reason). Never prints the request (it holds credentials)."""
    wait = GAP_S - (time.time() - _last[0])
    if wait > 0: time.sleep(wait)
    _last[0] = time.time()
    try:
        r = requests.post(ROOT + path, json=body, headers=hdr, timeout=30)
    except Exception as e:
        return False, type(e).__name__
    if r.status_code != 200: return False, f"HTTP {r.status_code}"
    j = r.json()
    return (True, j.get("data")) if j.get("status") is True else (False, f"api said: {j.get('message')} ({j.get('errorcode')})")


def login(env):
    miss = [k for k in ("ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_PASSWORD", "ANGEL_TOTP_SECRET") if not env.get(k)]
    if miss: sys.exit("Missing in .env: " + ", ".join(miss))
    ok, d = post(LOGIN, {"clientcode": env["ANGEL_CLIENT_CODE"], "password": env["ANGEL_PASSWORD"], "totp": pyotp.TOTP(env["ANGEL_TOTP_SECRET"]).now()}, headers(env["ANGEL_API_KEY"]))
    if not ok: sys.exit("LOGIN FAILED: " + str(d))
    return d["jwtToken"]


def windows(start, end):
    s = start
    while s <= end:
        yield s, min(s + dt.timedelta(days=WIN_DAYS - 1), end); s += dt.timedelta(days=WIN_DAYS)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--symbols", default=""); a.add_argument("--start", default="2021-01-01"); a.add_argument("--end", default="2026-12-18")
    a.add_argument("--retry-errors", action="store_true")
    x = a.parse_args()
    start, end = dt.date.fromisoformat(x.start), dt.date.fromisoformat(x.end)
    todo = [u for u in UNIVERSE if not x.symbols or u[0] in x.symbols.split(",")]
    out = os.path.join(HERE, OUT); os.makedirs(out, exist_ok=True)
    ledger = os.path.join(out, "_ledger.csv")
    done = {}
    if os.path.exists(ledger):
        for r in csv.DictReader(open(ledger)): done[(r["symbol"], r["window_start"])] = r["status"]
    skip_status = {"OK", "EMPTY"} if x.retry_errors else {"OK", "EMPTY", "ERROR"}
    env = load_env(); jwt = login(env); jwt_at = time.time()
    n = 0
    for sym, token in todo:
        wdir = os.path.join(out, "_windows", sym); os.makedirs(wdir, exist_ok=True)
        for s, e in windows(start, end):
            if done.get((sym, s.isoformat())) in skip_status: continue
            if time.time() - jwt_at > 3000: jwt = login(env); jwt_at = time.time()
            for attempt in range(6):
                ok, d = post(CANDLE, {"exchange": "NSE", "symboltoken": token, "interval": "ONE_MINUTE", "fromdate": f"{s} 09:15", "todate": f"{e} 15:30"}, headers(env["ANGEL_API_KEY"], jwt))
                if ok: break
                if any(t in str(d) for t in ("rate", "403", "429", "Too many", "Access denied")): print(f"  throttled, waiting 70 s ({sym} {s})", flush=True); time.sleep(70); continue
                if "401" in str(d) or "Token" in str(d): jwt = login(env); jwt_at = time.time(); continue
                break
            n += 1
            rows = d if ok and d else []
            status = "ERROR" if not ok else ("OK" if rows else "EMPTY")
            if rows:
                tmp = os.path.join(wdir, f"{s}.csv.tmp")
                with open(tmp, "w", newline="") as f: csv.writer(f).writerows([r[:6] for r in rows])
                os.replace(tmp, os.path.join(wdir, f"{s}.csv"))
            new = not os.path.exists(ledger)
            with open(ledger, "a", newline="") as f:
                w = csv.writer(f)
                if new: w.writerow(["symbol", "window_start", "window_end", "status", "rows", "reason", "fetched_at"])
                w.writerow([sym, s, e, status, len(rows), "" if ok else str(d)[:120], dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")])
            done[(sym, s.isoformat())] = status
            if n % 10 == 0: print(f"{sym} {s} {status} rows={len(rows)}  (windows this run: {n})", flush=True)
        # stock complete? merge all its windows into one csv
        wins = [s.isoformat() for s, _ in windows(start, end)]
        if all(done.get((sym, w)) in ("OK", "EMPTY") for w in wins):
            dst = os.path.join(out, f"{sym}.csv")
            if not os.path.exists(dst):
                rows = {}
                for p in sorted(glob.glob(os.path.join(wdir, "*.csv"))):
                    for r in csv.reader(open(p, newline="")): rows[r[0]] = r
                with open(dst + ".tmp", "w", newline="") as f:
                    w = csv.writer(f); w.writerow(["timestamp", "open", "high", "low", "close", "volume"])
                    for k in sorted(rows): w.writerow(rows[k])
                os.replace(dst + ".tmp", dst); print(f"== {sym} complete: {len(rows)} bars -> {dst}", flush=True)
    print("DONE. Windows fetched this run:", n, "| rerun with --retry-errors to redo failures")


if __name__ == "__main__":
    main()
