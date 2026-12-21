"""Merge one stock's window CSVs into data/consolidated/<SYMBOL>.csv (ts,o,h,l,c,v), only when all windows are in the ledger.
Usage: python3 scripts/consolidate_stock.py [SYMBOL ...]   (no args = every completed stock not yet consolidated)"""
import csv, glob, os, sys, collections
RAW, OUT, TOTAL = "data/raw/min1", "data/consolidated", 78
seen = collections.defaultdict(set)
for f in glob.glob(f"{RAW}/_ledger*.csv"):
    for r in csv.reader(open(f, newline="")):
        if len(r) >= 4 and r[3] in ("OK", "EMPTY"): seen[r[0]].add(r[1])
want = sys.argv[1:] or [s for s, w in seen.items() if len(w) >= TOTAL]
os.makedirs(OUT, exist_ok=True)
for sym in sorted(want):
    dst = f"{OUT}/{sym}.csv"
    if not sys.argv[1:] and os.path.exists(dst): continue
    rows = {}
    for f in sorted(glob.glob(f"{RAW}/{sym}/*.csv")):
        for i, r in enumerate(csv.reader(open(f, newline=""))):
            if i == 0 and r and r[0] == "ts": continue
            if len(r) >= 6: rows[r[0]] = r[:6]
    tmp = dst + ".tmp"
    with open(tmp, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["ts", "o", "h", "l", "c", "v"])
        for k in sorted(rows): w.writerow(rows[k])
    os.replace(tmp, dst)
    print(sym, len(rows), "rows ->", dst, f"{os.path.getsize(dst)/1e6:.1f} MB")
