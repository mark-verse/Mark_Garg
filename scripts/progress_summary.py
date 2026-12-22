"""Compact download-progress summary (no credentials). Prints CSV rows: symbol,windows_done,windows_total,empty,error,last_window."""
import csv, glob, datetime, collections
done = collections.defaultdict(lambda: collections.Counter()); last = {}; seen = set(); best = {}
for f in glob.glob("data/raw/min1/_ledger*.csv"):
    with open(f, newline="") as fh:
        for r in csv.reader(fh):
            if len(r) < 4: continue
            sym, win, st = r[0], r[1], r[3]
            if st not in ("OK", "EMPTY", "ERROR"): continue
            if (sym, win) in seen and st == "ERROR": continue      # a later success replaces an earlier failure
            best[(sym, win)] = st; seen.add((sym, win))
            last[sym] = max(last.get(sym, ""), win)
for (s, _), st in best.items(): done[s][st] += 1
uni = [r["symbol"] for r in csv.DictReader(open("data/ref/nifty100_universe.csv"))]
tot = 78
print("symbol,done,of,empty,error,last_window")
for s in uni:
    c = done[s]; print(f"{s},{sum(c.values())},{tot},{c['EMPTY']},{c['ERROR']},{last.get(s,'')}")
tot_done = sum(sum(c.values()) for c in done.values())
bad = sum(c["ERROR"] for c in done.values())
print(f"TOTAL,{tot_done},{tot*len(uni)},failed (need retry):,{bad},{datetime.datetime.now(datetime.timezone.utc):%Y-%m-%d %H:%M}Z")
