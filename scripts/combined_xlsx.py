"""One workbook, one sheet per finished stock: data/excel/NIFTY100_minute_bars.xlsx (sheet name = symbol, columns timestamp,open,high,low,close,volume).
Reads data/consolidated/<SYMBOL>.csv (run scripts/consolidate_stock.py first). Rebuilt in full each run (xlsx cannot be appended in place)."""
import csv, glob, os, xlsxwriter
syms = [os.path.basename(f)[:-4] for f in sorted(glob.glob("data/consolidated/*.csv"))]
dst = "data/excel/NIFTY100_minute_bars.xlsx"; tmp = dst + ".tmp"
wb = xlsxwriter.Workbook(tmp, {"constant_memory": True})
for sym in syms:
    ws = wb.add_worksheet(sym[:31])
    rows = csv.reader(open(f"data/consolidated/{sym}.csv", newline="")); next(rows)
    for j, h in enumerate(["timestamp", "open", "high", "low", "close", "volume"]): ws.write(0, j, h)
    n = 0
    for n, r in enumerate(rows, 1):
        ws.write_string(n, 0, r[0])
        for j in range(1, 6): ws.write_number(n, j, float(r[j]))
    print(sym, n, flush=True)
info = wb.add_worksheet("info")
for i, t in enumerate(["Angel One SmartAPI 1-minute candles, NSE cash, NIFTY 100 (today's members; survivorship bias)",
                       "Range 2021-01-01 to 2026-12-18. Prices may be unadjusted for splits/bonuses (status UNKNOWN).",
                       f"Sheets: {len(syms)} stocks"]): info.write(i, 0, t)
wb.close(); os.replace(tmp, dst); print("done", dst, f"{os.path.getsize(dst)/1e6:.0f} MB")
