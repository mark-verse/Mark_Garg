"""Official NSE events from the daily PR bulletins (data/raw/nse_pr): corporate actions by ex-date, results board meetings, raw (unadjusted) daily prices.
Old tickers are mapped to today's symbol; every mapping is checked by price continuity in scripts/check_adjustment.py."""
from __future__ import annotations
import csv, glob, os, re
from collections import defaultdict
from functools import lru_cache
ROOT = "data/raw/nse_pr"
ALIAS = {"ZOMATO": "ETERNAL", "LTIM": "LTM", "LTI": "LTM", "ADANITRANS": "ADANIENSOL", "MCDOWELL-N": "UNITDSPR", "MOTHERSUMI": "MOTHERSON",
         "TATAMOTORS": "TMPV", "CADILAHC": "ZYDUSLIFE", "SRTRANSFIN": "SHRIRAMFIN", "ABB": "ABB"}


def _iso(s):
    s = s.strip()
    if re.fullmatch(r"\d{4}-\d\d-\d\d", s): return s            # bulletin format changed to ISO dates in late 2025
    m = re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", s); return f"{m[3]}-{m[2]}-{m[1]}" if m else None


def parse_purpose(p: str) -> dict:
    """{'div': Rs per share total or None if amount not stated, 'factor': price divisor from bonus/split, 'other': bool for rights/demerger/scheme}."""
    u = p.upper(); out = dict(div=0.0, factor=1.0, other=False, raw=p.strip())
    m = re.search(r"BON(?:US)?\s*-?\s*(\d+)\s*:\s*(\d+)", u)
    if m and not re.search(r"DEBT|NCRPS|DEBENTURE", u): out["factor"] *= (int(m[1]) + int(m[2])) / int(m[2])
    m = re.search(r"SPL(?:IT|T)?\s*(?:F\w*M)?\s*(?:R[SE]\.?)?\s*(\d+(?:\.\d+)?)\s*(?:/-)?\s*TO\s*(?:R[SE]\.?)?\s*(\d+(?:\.\d+)?)", u)
    if m and float(m[2]) > 0: out["factor"] *= float(m[1]) / float(m[2])
    if re.search(r"RIGHT|RGHT|DEMERG|SCH|SPIN|ARRANG|CAPITAL", u): out["other"] = True
    if "DIV" in u:
        a = [float(x) for x in re.findall(r"R[SE]\s*\.?\s*-?\s*(\d+(?:\.\d+)?)", u)] if out["factor"] == 1.0 else []
        out["div"] = sum(a) if a else None
    return out


@lru_cache(None)
def actions() -> dict:
    """{symbol: {ex_date: {'div','factor','other','raw'}}} from EQ/BE rows, purposes on the same ex-date combined."""
    seen = set()
    for f in sorted(glob.glob(f"{ROOT}/bc/*.txt")):
        for r in csv.reader(open(f, errors="replace")):
            if len(r) >= 10 and r[0].strip() in ("EQ", "BE") and _iso(r[6]):
                s = r[1].strip(); seen.add((ALIAS.get(s, s), _iso(r[6]), re.sub(r"\s+", " ", r[9].strip())))
    out = defaultdict(dict)
    for s, d, p in sorted(seen):
        q = parse_purpose(p); c = out[s].get(d)
        if not c: out[s][d] = q
        else:
            c["factor"] *= q["factor"]; c["other"] |= q["other"]; c["raw"] += " + " + q["raw"]
            c["div"] = max(c["div"] or 0, q["div"] or 0) if (c["div"] is not None and q["div"] is not None) else None
    return dict(out)


@lru_cache(None)
def raw_prices() -> dict:
    """{symbol: {date: (prev_close, open, close, volume)}} as printed by the exchange, unadjusted, EQ/BE series only."""
    out = defaultdict(dict)
    want = {r["symbol"] for r in csv.DictReader(open("data/ref/nifty100_universe.csv"))}
    for f in sorted(glob.glob(f"{ROOT}/pd/*.txt")):
        d = os.path.basename(f)[:10]
        for r in csv.reader(open(f, errors="replace")):
            if len(r) > 10 and r[1].strip() in ("EQ", "BE"):
                s = r[2].strip(); s = ALIAS.get(s, s)
                if s in want:
                    try: out[s][d] = (float(r[4]), float(r[5]), float(r[8]), float(r[10]))
                    except ValueError: pass
    return dict(out)


@lru_cache(None)
def results_days() -> dict:
    """{symbol: {date: first_bulletin_date_that_listed_it}} for board meetings whose purpose mentions financial results."""
    out = defaultdict(dict)
    for f in sorted(glob.glob(f"{ROOT}/bm/*.txt")):
        for ln in open(f, errors="replace"):
            if "result" not in ln.lower(): continue
            m = re.search(r"(\S+)\s*:\s*(\d\d[/-]\d\d[/-]\d{4}|\d\d-[A-Za-z]{3}-\d{4})\s*:", ln)
            if not m: continue
            d = m[2].replace("-", "/"); p = d.split("/")
            if not p[1].isdigit(): p[1] = f"{'JanFebMarAprMayJunJulAugSepOctNovDec'.index(p[1].title())//3+1:02d}"
            s = ALIAS.get(m[1], m[1]); out[s].setdefault(f"{p[2]}-{p[1]}-{p[0]}", os.path.basename(f)[:10])
    return dict(out)
