"""One Excel workbook per finished stock: data/excel/<SYMBOL>.xlsx (sheet 'bars': ts,open,high,low,close,volume; sheet 'info').
Built from data/consolidated/<SYMBOL>.csv (run scripts/consolidate_stock.py first). Usage: [SYMBOL ...] (no args = all not yet built)."""
import csv, glob, os, sys, xlsxwriter
src = sys.argv[1:] or [os.path.basename(f)[:-4] for f in sorted(glob.glob("data/consolidated/*.csv"))]
for sym in src:
    dst = f"data/excel/{sym}.xlsx"
    if not sys.argv[1:] and os.path.exists(dst): continue
    rows = csv.reader(open(f"data/consolidated/{sym}.csv", newline=""))
    next(rows)
    tmp = dst + ".tmp"
    wb = xlsxwriter.Workbook(tmp, {"constant_memory": True})
    ws = wb.add_worksheet("bars")
    for j, h in enumerate(["timestamp", "open", "high", "low", "close", "volume"]): ws.write(0, j, h)
    n = 0
    for n, r in enumerate(rows, 1):
        ws.write_string(n, 0, r[0])
        for j in range(1, 6): ws.write_number(n, j, float(r[j]))
    info = wb.add_worksheet("info")
    for i, line in enumerate([f"symbol: {sym}", "source: Angel One SmartAPI, 1-minute candles, NSE cash", f"bars: {n}",
                              "prices may be unadjusted for splits/bonuses (status UNKNOWN)"]): info.write(i, 0, line)
    wb.close(); os.replace(tmp, dst)
    print(sym, n, "bars ->", dst, f"{os.path.getsize(dst)/1e6:.1f} MB")
