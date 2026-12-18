"""Download NSE daily index closing files (incl. India VIX) for the dates we hold F&O bhavcopy for."""
import os, sys, time, subprocess, glob, re
OUT = "data/raw/ind"
dates = sorted({re.search(r"(\d{8})", os.path.basename(p)).group(1) for p in glob.glob("data/raw/fo_fut/2*.csv.gz")})
ok = miss = 0
for d in dates:
    dst = f"{OUT}/{d}.csv"
    if os.path.exists(dst): ok += 1; continue
    ddmmyyyy = d[6:8] + d[4:6] + d[0:4]
    url = f"https://archives.nseindia.com/content/indices/ind_close_all_{ddmmyyyy}.csv"
    r = subprocess.run(["curl", "-s", "-m", "30", "-o", dst, "-w", "%{http_code}", url], capture_output=True, text=True)
    if r.stdout != "200": 
        if os.path.exists(dst): os.remove(dst)
        miss += 1
    else: ok += 1
print("ok", ok, "missing", miss)
