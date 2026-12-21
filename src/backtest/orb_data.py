"""Load Angel One minute files into stock-days for the ORB backtest. Classifies every stock-day; nothing is filled or dropped silently.
A day is USABLE only with every minute 09:15..15:14 present (360 bars; Amendment 1). Bars from 15:15 on are ignored and counted."""
from __future__ import annotations
import glob, os
import pandas as pd

OPEN_MIN, CLOSE_MIN = 9 * 60 + 15, 15 * 60 + 14
CA_JUMP = 0.20          # open vs previous usable close beyond this => UNKNOWN (possible unadjusted corporate action)


def load_stock(symbol: str, root: str = "data/raw/min1") -> tuple[dict, dict]:
    """Returns ({date: [(o,h,l,c), ...360]}, stats). stats counts every exclusion reason."""
    files = sorted(glob.glob(f"{root}/{symbol}/*.csv"))
    st = dict(files=len(files), days_seen=0, usable=0, partial=0, ca_unknown=0, bars_after_1514_ignored=0, duplicate_minutes=0)
    if not files: return {}, st
    df = pd.concat([pd.read_csv(f, header=None, names=["ts", "o", "h", "l", "c", "v"]) for f in files], ignore_index=True)
    df["d"] = df["ts"].str[:10]; df["m"] = df["ts"].str[11:13].astype(int) * 60 + df["ts"].str[14:16].astype(int)
    st["duplicate_minutes"] = int(df.duplicated(["d", "m"]).sum()); df = df.drop_duplicates(["d", "m"])
    st["bars_after_1514_ignored"] = int((df["m"] > CLOSE_MIN).sum())
    df = df[(df["m"] >= OPEN_MIN) & (df["m"] <= CLOSE_MIN)].sort_values(["d", "m"])
    days, prev_close = {}, None
    for d, g in df.groupby("d", sort=True):
        st["days_seen"] += 1
        if len(g) != CLOSE_MIN - OPEN_MIN + 1: st["partial"] += 1; continue
        bars = list(zip(g["o"], g["h"], g["l"], g["c"]))
        if prev_close and abs(bars[0][0] / prev_close - 1) > CA_JUMP: st["ca_unknown"] += 1; prev_close = bars[-1][3]; continue
        days[d] = bars; prev_close = bars[-1][3]; st["usable"] += 1
    return days, st
