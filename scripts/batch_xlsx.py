"""Workbooks of 10 stocks each (one sheet per stock): data/excel/NIFTY100_partNN.xlsx, membership in data/excel/batches.json.
Assigns finished stocks (data/consolidated/*.csv, by finish time) to batches of 10; builds a part only once it has 10 stocks
(or with --final for the last short part). Never rebuilds an existing part. Prints the parts built."""
import csv, glob, json, os, sys, xlsxwriter
BJ = "data/excel/batches.json"
b = json.load(open(BJ)) if os.path.exists(BJ) else {}
have = {s for v in b.values() for s in v}
new = [os.path.basename(f)[:-4] for f in sorted(glob.glob("data/consolidated/*.csv"), key=os.path.getmtime)]
new = [s for s in new if s not in have]
final = "--final" in sys.argv
while len(new) >= 10 or (final and new):
    b[f"part{len(b)+1:02d}"] = new[:10]; new = new[10:]
json.dump(b, open(BJ, "w"), indent=1)
for part, syms in b.items():
    dst = f"data/excel/NIFTY100_{part}.xlsx"
    if os.path.exists(dst): continue
    wb = xlsxwriter.Workbook(dst + ".tmp", {"constant_memory": True})
    for sym in syms:
        ws = wb.add_worksheet(sym[:31]); rows = csv.reader(open(f"data/consolidated/{sym}.csv", newline="")); next(rows)
        for j, h in enumerate(["timestamp", "open", "high", "low", "close", "volume"]): ws.write(0, j, h)
        for n, r in enumerate(rows, 1):
            ws.write_string(n, 0, r[0])
            for j in range(1, 6): ws.write_number(n, j, float(r[j]))
    info = wb.add_worksheet("info")
    for i, t in enumerate(["Angel One SmartAPI 1-minute candles, NSE cash, NIFTY 100 (today's members; survivorship bias)",
                           "Range 2021-01-01 to 2026-12-18. Prices may be unadjusted for splits/bonuses (status UNKNOWN).",
                           "Sheets: " + ", ".join(syms)]): info.write(i, 0, t)
    wb.close(); os.replace(dst + ".tmp", dst)
    print(part, ",".join(syms), f"{os.path.getsize(dst)/1e6:.0f} MB", flush=True)
