"""Fast per-stock cache of usable minute days: data/raw/cache/<SYM>.npz with dates[D], px[D,360,4] (o,h,l,c), vol[D,360], plus last close of EVERY seen day.
Same usable-day rule as orb_data (all 360 minutes 09:15..15:14 present). No jump filter here: corporate actions are handled from NSE records."""
import glob, os, sys
import numpy as np, pandas as pd
OUT = "data/raw/cache"


def build(sym):
    df = pd.read_csv(f"data/consolidated/{sym}.csv")
    d = df["ts"].str[:10]; m = df["ts"].str[11:13].astype(int) * 60 + df["ts"].str[14:16].astype(int) - 555
    df = df.assign(d=d, m=m).drop_duplicates(["d", "m"]); allday = df[(df.m >= 0) & (df.m < 375)]
    last = allday.groupby("d")["c"].last(); first = allday[allday.m == 0].set_index("d")["o"]; dayvol = allday.groupby("d")["v"].sum()
    g = df[(df.m >= 0) & (df.m < 360)].sort_values(["d", "m"]); n = g.groupby("d").size(); ok = n.index[n == 360]
    g = g[g.d.isin(set(ok))]
    np.savez(f"{OUT}/{sym}.npz", dates=np.array(ok, dtype="U10"), px=g[["o", "h", "l", "c"]].to_numpy(np.float64).reshape(-1, 360, 4),
             vol=g["v"].to_numpy(np.float64).reshape(-1, 360), all_dates=np.array(last.index, dtype="U10"), all_close=last.to_numpy(),
             all_open=first.reindex(last.index).to_numpy(), all_vol=dayvol.to_numpy())
    return sym, len(ok), len(last)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    from concurrent.futures import ProcessPoolExecutor
    syms = sorted(os.path.basename(f)[:-4] for f in glob.glob("data/consolidated/*.csv")); syms = [s for s in syms if not os.path.exists(f"{OUT}/{s}.npz")]
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(build, syms): pass
    print("cached", len(glob.glob(OUT + "/*.npz")))
