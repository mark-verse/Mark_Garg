"""S12: the 60 fully-downloaded NIFTY 100 stocks with the most usable days (data completeness only; no performance used)."""
import csv, glob, os, sys
sys.path.insert(0, ".")
from concurrent.futures import ProcessPoolExecutor
from src.backtest.orb_data import load_stock
def usable(s): return load_stock(s)[1]["usable"]


if __name__ == "__main__":
    syms = sorted(os.path.basename(f)[:-4] for f in glob.glob("data/consolidated/*.csv"))
    with ProcessPoolExecutor(4) as ex:
        n = dict(zip(syms, ex.map(usable, syms)))
    top = sorted(syms, key=lambda s: (-n[s], s))[:60]
    open("data/ref/s12_universe_60.txt", "w").write("\n".join(sorted(top)) + "\n")
    print("finished stocks:", len(syms), "| picked: 60 | usable days picked min/max:", n[top[-1]], n[top[0]])
    print("left out:", {s: n[s] for s in syms if s not in top})
