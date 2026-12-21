"""Angel One SmartAPI: READ-ONLY price-history client (login + getCandleData). No order endpoints exist here by design.
Credentials come from .env (gitignored) and are never printed or logged. Endpoints per the official smartapi-python SDK routes.
Every failure returns a tagged Result (ok/UNKNOWN reason) instead of a guessed value (D-005, D-006)."""
from __future__ import annotations
import os, time, requests, pyotp
from dataclasses import dataclass

ROOT = "https://apiconnect.angelone.in"
LOGIN = "/rest/auth/angelbroking/user/v1/loginByPassword"
CANDLE = "/rest/secure/angelbroking/historical/v1/getCandleData"
TIMEOUT_S, RETRIES = 20, 2      # GUESS (D-003 ledger style): revisit after real failures
MIN_GAP_S = 0.6                 # GUESS: strictest of the two conflicting published limits (2/s vs 3/s) with margin


@dataclass
class Result:
    ok: bool
    data: object = None
    reason: str = ""            # when not ok: why, so UNKNOWN is never mistaken for "no data" (rule 2)


def load_env(path: str = ".env") -> dict:
    env = {}
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1); env[k.strip()] = v.strip()
    return env


def _headers(key: str, token: str | None = None) -> dict:
    h = {"Content-Type": "application/json", "Accept": "application/json", "X-UserType": "USER", "X-SourceID": "WEB",
         "X-ClientLocalIP": "127.0.0.1", "X-ClientPublicIP": "127.0.0.1", "X-MACAddress": "00:00:00:00:00:00", "X-PrivateKey": key}
    if token: h["Authorization"] = "Bearer " + token
    return h


_last = [0.0]
def _post(path: str, body: dict, headers: dict) -> Result:
    err = ""
    for attempt in range(RETRIES + 1):
        wait = MIN_GAP_S - (time.time() - _last[0])
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        try:
            r = requests.post(ROOT + path, json=body, headers=headers, timeout=TIMEOUT_S)
            if r.status_code == 200:
                j = r.json()
                if j.get("status") is True: return Result(True, j.get("data"))
                return Result(False, None, f"api said: {j.get('message')} ({j.get('errorcode')})")   # a real refusal: do not retry blindly
            err = f"HTTP {r.status_code}"
            if r.status_code in (401, 403): return Result(False, None, err)
        except Exception as e:
            err = type(e).__name__             # never include the request (it holds credentials)
        time.sleep(1.5 * (attempt + 1))
    return Result(False, None, f"UNKNOWN after {RETRIES + 1} tries: {err}")


def login(env: dict) -> Result:
    need = ("ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_PASSWORD", "ANGEL_TOTP_SECRET")
    miss = [k for k in need if not env.get(k)]
    if miss: return Result(False, None, "missing in .env: " + ", ".join(miss))
    totp = pyotp.TOTP(env["ANGEL_TOTP_SECRET"]).now()
    r = _post(LOGIN, {"clientcode": env["ANGEL_CLIENT_CODE"], "password": env["ANGEL_PASSWORD"], "totp": totp}, _headers(env["ANGEL_API_KEY"]))
    return Result(True, r.data["jwtToken"]) if r.ok else r


def candles(env: dict, jwt: str, token: str, interval: str, frm: str, to: str, exchange: str = "NSE") -> Result:
    """frm/to 'YYYY-MM-DD HH:MM'. Rows: [iso_ts, o, h, l, c, v]. ONE_MINUTE max 30 days per call (official release note)."""
    return _post(CANDLE, {"exchange": exchange, "symboltoken": token, "interval": interval, "fromdate": frm, "todate": to}, _headers(env["ANGEL_API_KEY"], jwt))
