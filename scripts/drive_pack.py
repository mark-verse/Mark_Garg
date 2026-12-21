"""Pack finished stocks for Google Drive (connector limit ~7 MB per file): data/drive/<SYMBOL>_2021-2023.zip and <SYMBOL>_2024-2026.zip,
each holding one CSV (timestamp,open,high,low,close,volume). Prints 'name sha256 size' per file written. Usage: [SYMBOL ...] (no args = all consolidated, not yet packed)."""
import csv, glob, hashlib, os, sys, zipfile
syms = sys.argv[1:] or [os.path.basename(f)[:-4] for f in sorted(glob.glob("data/consolidated/*.csv"))]
for sym in syms:
    parts = {f"{sym}_2021-2023": [], f"{sym}_2024-2026": []}
    if not sys.argv[1:] and all(os.path.exists(f"data/drive/{n}.zip") for n in parts): continue
    rows = csv.reader(open(f"data/consolidated/{sym}.csv", newline="")); head = next(rows)
    for r in rows: parts[f"{sym}_2021-2023" if r[0] < "2024" else f"{sym}_2024-2026"].append(r)
    for name, rs in parts.items():
        dst = f"data/drive/{name}.zip"; tmp = dst + ".tmp"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            with z.open(f"{name}.csv", "w") as fh:
                w = csv.writer(__import__("io").TextIOWrapper(fh, newline="", write_through=True))
                w.writerow(["timestamp", "open", "high", "low", "close", "volume"]); w.writerows(rs)
        os.replace(tmp, dst)
        print(name, hashlib.sha256(open(dst, "rb").read()).hexdigest(), os.path.getsize(dst), flush=True)
