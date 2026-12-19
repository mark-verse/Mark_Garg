"""Data-quality checks. Every check returns a tri-state Check: YES (verified), NO (violated), UNKNOWN (could not verify).
Nothing returns YES by default. Each check names the real case that justifies it (docs/DECISIONS.md)."""
from __future__ import annotations
import csv, datetime as dt, glob, os
from collections import defaultdict
from src.core.tri import Check, Tri
from src.data import calendar as cal

STORE_PATH = {"fo_idx": "data/raw/fo_idx/{ymd}.csv", "fo_all": "data/raw/fo_all/{ymd}.csv.gz",
              "fo_fut": "data/raw/fo_fut/{ymd}.csv.gz", "ind": "data/raw/ind/{ymd}.csv"}
PRICE_TOL_BPS = 1.0          # GUESS: observed disagreement is exactly 0.000 bps on 516/516 days; revisit at first deviation
LOT_WINDOW_DAYS = 35         # GUESS: one monthly cycle; observed lot changes within 14d of expiry: 0
MAX_STALE_TRADING_DAYS = 1   # GUESS: no measurement of publication delays yet


def coverage(store: str, rows: dict, today: dt.date, root: str = ".") -> Check:
    """Every TRADING day has its file. An UNKNOWN calendar day older than the publication lag means completeness cannot be claimed."""
    missing, unknown = [], []
    for k, r in sorted(rows.items()):
        d = dt.date.fromisoformat(k)
        if d > today: continue
        if r["state"] == "TRADING" and not os.path.exists(os.path.join(root, STORE_PATH[store].format(ymd=d.strftime("%Y%m%d")))): missing.append(k)
        if r["state"] == "UNKNOWN" and (today - d).days >= cal.LAG_DAYS: unknown.append(k)
    if missing: return Check(f"coverage:{store}", Tri.NO, f"{len(missing)} trading days missing, first {missing[:3]}", case="D-005")
    if unknown: return Check(f"coverage:{store}", Tri.UNKNOWN, f"{len(unknown)} calendar days unresolved: {unknown[:3]}", case="D-005")
    return Check(f"coverage:{store}", Tri.YES, "all confirmed trading days present", case="D-005")


def freshness(rows: dict, today: dt.date, root: str = ".") -> Check:
    """Latest confirmed TRADING day <= today must exist in fo_idx; staleness counted in TRADING days, not calendar days."""
    td = [k for k, r in sorted(rows.items()) if r["state"] == "TRADING" and dt.date.fromisoformat(k) <= today]
    if not td: return Check("freshness", Tri.UNKNOWN, "calendar has no trading days", case="GUESS")
    have = [k for k in td if os.path.exists(os.path.join(root, STORE_PATH["fo_idx"].format(ymd=k.replace("-", ""))))]
    if not have: return Check("freshness", Tri.NO, "no data at all", case="GUESS")
    behind = len(td) - 1 - td.index(have[-1])
    if behind > MAX_STALE_TRADING_DAYS: return Check("freshness", Tri.NO, f"latest data {have[-1]} is {behind} trading days behind {td[-1]}", case="GUESS")
    return Check("freshness", Tri.YES, f"latest data {have[-1]}, newest trading day {td[-1]}", case="GUESS")


def lot_invariants(root: str = ".") -> Check:
    """(a) one lot size per (underlying, expiry, day); (b) no lot change inside LOT_WINDOW_DAYS of expiry for a live contract.
    Case D-004: an earlier 'lot-size quirk' (NIFTY 2025-01-30 expiry at lot 25 while others were 75) was mis-diagnosed as a data
    error; lot is per CONTRACT. A mid-trade lot change would silently mis-size P&L, so (b) must hold or the run is flagged."""
    v_a, v_b, ser = [], [], defaultdict(dict)
    for p in sorted(glob.glob(os.path.join(root, "data/raw/fo_idx/2*.csv"))):
        d = dt.datetime.strptime(os.path.basename(p)[:8], "%Y%m%d").date(); per = defaultdict(set)
        for r in csv.DictReader(open(p)):
            if r["FinInstrmTp"] == "IDO": per[(r["TckrSymb"], r["XpryDt"])].add(r["NewBrdLotQty"])
        for k, v in per.items():
            if len(v) > 1: v_a.append((str(d), k, sorted(v)))
            ser[k][d] = next(iter(v))
    for (sym, e), s in ser.items():
        ed, ds = dt.date.fromisoformat(e), sorted(s)
        for a, b in zip(ds, ds[1:]):
            if s[a] != s[b] and (ed - b).days <= LOT_WINDOW_DAYS: v_b.append((sym, e, str(b), s[a], s[b]))
    if not ser: return Check("lot_invariants", Tri.UNKNOWN, "no index option data to check", case="D-004")
    if v_a or v_b: return Check("lot_invariants", Tri.NO, f"{len(v_a)} same-day conflicts {v_a[:2]}, {len(v_b)} late changes {v_b[:2]}", case="D-004")
    return Check("lot_invariants", Tri.YES, f"{len(ser)} contracts: one lot per contract-day, no change within {LOT_WINDOW_DAYS}d of expiry", case="D-004")


def price_crosscheck(root: str = ".") -> Check:
    """NIFTY underlying in F&O bhavcopy vs Nifty 50 close in the index file: two NSE files, two pipelines (same publisher: the
    independence is limited and stated). Disagreement above PRICE_TOL_BPS on any day => NO."""
    bad, n = [], 0
    for p in sorted(glob.glob(os.path.join(root, "data/raw/fo_idx/2*.csv"))):
        d = os.path.basename(p)[:8]; ip = os.path.join(root, f"data/raw/ind/{d}.csv")
        if not os.path.exists(ip): continue
        fo = [float(r["UndrlygPric"]) for r in csv.DictReader(open(p)) if r["TckrSymb"] == "NIFTY" and r["UndrlygPric"]]
        ix = [float(r["Closing Index Value"]) for r in csv.DictReader(open(ip)) if r["Index Name"].strip() == "Nifty 50"]
        if not fo or not ix: continue
        n += 1
        if abs(fo[0] / ix[0] - 1) * 1e4 > PRICE_TOL_BPS: bad.append((d, round(abs(fo[0] / ix[0] - 1) * 1e4, 2)))
    if n == 0: return Check("price_crosscheck", Tri.UNKNOWN, "no overlapping days to compare", case="GUESS")
    if bad: return Check("price_crosscheck", Tri.NO, f"{len(bad)}/{n} days differ > {PRICE_TOL_BPS} bp, first {bad[:3]}", case="GUESS")
    return Check("price_crosscheck", Tri.YES, f"{n} days agree within {PRICE_TOL_BPS} bp (same publisher: limited independence)", case="GUESS")


def phantom_expiries(root: str = ".") -> list[str]:
    """Expiry dates present in contract rows on which that contract never traded (re-dated contracts). Informational: engines must ignore them (D-001)."""
    listed, real = set(), set()
    for p in sorted(glob.glob(os.path.join(root, "data/raw/fo_idx/2*.csv"))):
        for r in csv.DictReader(open(p)):
            if r["FinInstrmTp"] == "IDO":
                listed.add(r["XpryDt"])
                if r["XpryDt"] == r["TradDt"]: real.add(r["XpryDt"])
    return sorted(e for e in listed if e not in real and e <= max(real))
