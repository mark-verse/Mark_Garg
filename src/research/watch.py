"""Which stocks NSE's own surveillance and circuit-band lists rule out, by the list dated that day (data from src/data/watchlists.py)."""
import csv, glob, os
import numpy as np
from src.research import daily_panel as d


def blocked(P, asm=True, band=True):
    """day x stock: ineligible by the list dated that day (or the latest earlier one)."""
    M, ix, rn = np.zeros(P.U.shape, bool), {str(s): j for j, s in enumerate(P.S)}, d.renames(); have = {os.path.basename(f)[:10]: f for f in glob.glob("data/raw/watch/*.csv")}
    for t, day in enumerate(P.D):
        if day not in have:
            if t and day > min(have): M[t] = M[t - 1]
            continue
        for r in csv.reader(open(have[day])):
            j = ix.get(d.canon(r[0], day, rn))
            if j is not None and ((band and r[1] in ("2", "5", "10")) or (asm and any(x not in ("", "100", "-", "NA") for x in r[2:5]))): M[t, j] = True
    return M
