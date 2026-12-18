"""S4: India VIX vs forward realised NIFTY vol (variance risk premium). Pre-registered in backtests/TRIALS.md."""
import glob, math, os, sys
import numpy as np, pandas as pd

def load():
    rows = []
    for p in sorted(glob.glob("data/raw/ind/*.csv")):
        d = pd.read_csv(p)
        d["Index Name"] = d["Index Name"].str.strip()
        n = d[d["Index Name"] == "Nifty 50"]; v = d[d["Index Name"] == "India VIX"]
        if len(n) and len(v):
            rows.append((pd.to_datetime(n["Index Date"].iloc[0], format="%d-%m-%Y"),
                         float(n["Closing Index Value"].iloc[0]), float(v["Closing Index Value"].iloc[0])))
    return pd.DataFrame(rows, columns=["date", "nifty", "vix"]).drop_duplicates("date").set_index("date").sort_index()

def rv(r): return float(np.sqrt((np.asarray(r) ** 2).mean() * 252))

def build(df):
    r = np.log(df["nifty"]).diff().values
    out = []
    for i in range(20, len(df) - 5):
        out.append((df.index[i], df["vix"].iloc[i] / 100, rv(r[i - 19:i + 1]), rv(r[i + 1:i + 6])))
    o = pd.DataFrame(out, columns=["date", "iv", "rv_back", "rv_fwd"]).set_index("date")
    o["vrp"] = o["iv"] - o["rv_fwd"]; o["ratio"] = o["iv"] / o["rv_back"]
    return o

def stat(x, label):
    x = np.asarray(x); n = len(x)
    if n < 2: print(label, "n", n); return
    m, s = x.mean(), x.std(ddof=1)
    print(f"{label:34s} n={n:3d} mean VRP={m*100:6.2f} vol-pts  t={m/(s/math.sqrt(n)):5.2f}  hit(>0)={np.mean(x>0):.0%}  median={np.median(x)*100:6.2f}")

if __name__ == "__main__":
    df = load(); o = build(df)
    print("days", len(df), df.index[0].date(), "->", df.index[-1].date())
    for name, a, b in (("IS", "2024-11-21", "2025-12-31"), ("OOS", "2026-01-01", "2026-12-18")):
        if name == "OOS" and "--oos" not in sys.argv: continue
        w = o.loc[a:b]
        print(f"== {name} ==")
        for off in range(5):  # all 5 non-overlapping phases, for robustness
            sub = w.iloc[off::5]
            stat(sub["vrp"], f"H1 all days (phase {off})")
        sub = w.iloc[0::5]; stat(sub[sub["ratio"] >= 1.2]["vrp"], "H2 ratio>=1.2 (phase 0)")
        stat(sub[sub["ratio"] < 1.2]["vrp"], "complement ratio<1.2 (phase 0)")
        print(f"mean iv {w['iv'].mean()*100:.1f}  mean rv_fwd {w['rv_fwd'].mean()*100:.1f}")
