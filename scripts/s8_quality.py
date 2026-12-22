"""Per-stock data-quality table for S8 (ORB): only stocks whose 78 windows are all in the ledger (OK/EMPTY). Read-only; runs no backtest."""
import csv, glob, sys, collections
sys.path.insert(0, ".")
from src.backtest.orb_data import load_stock
seen, status = collections.defaultdict(set), collections.defaultdict(collections.Counter)
for f in glob.glob("data/raw/min1/_ledger*.csv"):
    for r in csv.DictReader(open(f)):
        if r["status"] in ("OK", "EMPTY"): seen[r["symbol"]].add(r["window_start"])
        status[r["symbol"]][r["status"]] += 1
fin = sorted(s for s, w in seen.items() if len(w) >= 78)
print(f"{'symbol':<12}{'days_seen':>10}{'usable':>8}{'partial':>9}{'ca_unknown':>11}{'empty_win':>10}{'err_win':>8}{'first_usable':>14}{'after1514':>10}")
tot = collections.Counter()
for s in fin:
    days, st = load_stock(s)
    first = min(days) if days else "-"
    print(f"{s:<12}{st['days_seen']:>10}{st['usable']:>8}{st['partial']:>9}{st['ca_unknown']:>11}{status[s]['EMPTY']:>10}{status[s]['ERROR']:>8}{first:>14}{st['bars_after_1514_ignored']:>10}")
    for k in ("days_seen", "usable", "partial", "ca_unknown"): tot[k] += st[k]
print(f"{'TOTAL':<12}{tot['days_seen']:>10}{tot['usable']:>8}{tot['partial']:>9}{tot['ca_unknown']:>11}")
print(f"\nstocks included: {len(fin)} of 100 (finished downloads only)")
