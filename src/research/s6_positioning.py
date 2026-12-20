"""S6: index-derivatives positioning signals vs forward NIFTY returns. Pre-registered in backtests/TRIALS.md (2026-12-20).
Information test only (no PnL). Rows with unusable inputs are DROPPED AND COUNTED, never zero-filled (D-005)."""
import glob, os, sys
import numpy as np, pandas as pd
from src.research.vrp import load as load_ind

IS_END = pd.Timestamp("2025-12-31")

def day_features():
    ind = load_ind()
    rows, dropped = [], []
    for p in sorted(glob.glob("data/raw/fo_idx/2*.csv")):
        d = pd.read_csv(p); d = d[d["TckrSymb"].str.strip() == "NIFTY"]
        day = pd.to_datetime(os.path.basename(p)[:8], format="%Y%m%d")
        if day not in ind.index or d.empty: dropped.append((day, "no index/NIFTY rows")); continue
        o = d[d["FinInstrmTp"] == "IDO"]; f = d[d["FinInstrmTp"] == "IDF"]
        if o.empty or f.empty: dropped.append((day, "no options or futures")); continue
        ce, pe = o[o["OptnTp"] == "CE"]["OpnIntrst"].sum(), o[o["OptnTp"] == "PE"]["OpnIntrst"].sum()
        if ce <= 0: dropped.append((day, "zero call OI")); continue
        f = f.assign(x=pd.to_datetime(f["XpryDt"])).sort_values("x"); nf = f.iloc[0]
        spot = float(ind.loc[day, "nifty"])
        rows.append(dict(date=day, nifty=spot, vix=float(ind.loc[day, "vix"]), pcr=pe / ce,
                         basis=float(nf["SttlmPric"]) / spot - 1, fut_oi=float(nf["OpnIntrst"]), fut_exp=nf["x"]))
    return pd.DataFrame(rows).set_index("date").sort_index(), dropped

def signals(df):
    s = pd.DataFrame(index=df.index)
    ret = np.log(df["nifty"]).diff()
    s["A_pcr"] = df["pcr"]
    s["B_basis_dev"] = df["basis"] - df["basis"].rolling(60, min_periods=40).mean().shift(1)
    s["C_vix_chg"] = df["vix"].pct_change()
    # D only valid when OI compares the SAME futures contract on both days; otherwise UNKNOWN (NaN)
    same = df["fut_exp"] == df["fut_exp"].shift(1)
    s["D_buildup"] = (df["fut_oi"].pct_change().where(same)) * np.sign(ret)
    for h in (1, 5): s[f"fwd{h}"] = np.log(df["nifty"]).shift(-h) - np.log(df["nifty"])
    return s

def tstat(x, y):
    m = x.notna() & y.notna(); x, y = x[m], y[m]; n = len(x)
    if n < 10: return n, np.nan
    r = np.corrcoef(x, y)[0, 1]; return n, r * np.sqrt((n - 2) / (1 - r * r))

def tercile_spread(x, y):
    m = x.notna() & y.notna(); x, y = x[m], y[m]
    if len(x) < 30: return np.nan
    lo, hi = x.quantile(1 / 3), x.quantile(2 / 3)
    return y[x >= hi].mean() - y[x <= lo].mean()

def evaluate(s, lo, hi):
    w = s[(s.index > lo) & (s.index <= hi)]
    out = []
    for sig in ("A_pcr", "B_basis_dev", "C_vix_chg", "D_buildup"):
        for h in (1, 5):
            ww = w.iloc[::5] if h == 5 else w                 # non-overlapping weekly sample
            ww = ww[ww[f"fwd{h}"].notna()]
            n, t = tstat(ww[sig], ww[f"fwd{h}"]); sp = tercile_spread(ww[sig], ww[f"fwd{h}"])
            mid = ww.index[len(ww) // 2] if len(ww) else None
            t1 = tstat(ww[ww.index <= mid][sig], ww[ww.index <= mid][f"fwd{h}"])[1] if mid is not None else np.nan
            t2 = tstat(ww[ww.index > mid][sig], ww[ww.index > mid][f"fwd{h}"])[1] if mid is not None else np.nan
            out.append(dict(signal=sig, h=h, n=n, t=t, spread_bps=sp * 1e4 if sp == sp else np.nan, t_half1=t1, t_half2=t2))
    return pd.DataFrame(out)

def passes(r):
    return bool(abs(r.t) >= 2.8 and np.sign(r.t_half1) == np.sign(r.t_half2) == np.sign(r.t)
                and np.sign(r.spread_bps) == np.sign(r.t)) if r.t == r.t else False

if __name__ == "__main__":
    df, dropped = day_features(); s = signals(df)
    print(f"days used {len(df)}; dropped {len(dropped)}: {dropped[:5]}")
    is_s = s[s.index <= IS_END].copy()
    last_is = is_s.index.max()
    strad = is_s[f"fwd5"].isna().sum()
    print("== IS ==  bar: |t|>=2.8, same sign in both halves and in tercile spread")
    res = evaluate(s, pd.Timestamp("2000-01-01"), IS_END)
    res["PASS"] = [passes(r) for r in res.itertuples()]
    print(res.round(2).to_string(index=False))
    if "--oos" in sys.argv:
        print("== OOS (2026, run once) ==")
        o = evaluate(s, IS_END, pd.Timestamp("2100-01-01")); print(o.round(2).to_string(index=False))
