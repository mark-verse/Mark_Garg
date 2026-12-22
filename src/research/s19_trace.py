"""Diagnosis for S19: where the old 2% gap fade earned its gross profit. Older years only; selects nothing."""
import numpy as np, pandas as pd
from collections import defaultdict, Counter
from src.research import run_s19 as s, panel
from src.backtest import orb_portfolio, intraday_alt as ia, orb
panel.ROOT=s.OLD; import glob,os
P=panel.build(sorted(os.path.basename(f)[:-4] for f in glob.glob(s.OLD+"/*.npz"))); P=P[(P.date>=s.START)&(P.date<="2024-12-31")].copy(); P["rk"]=1.0; P["rvol5"]=P.rvol5.fillna(0); P["stale"]=P.stale.astype(bool)
bad=s.kept_out(sorted(P.date.unique())); P["out"]=[r in bad[d] for r,d in zip(P.sym,P.date)]
raw=P[(P.gap_raw.abs()>=.02)&(P.gap_raw.abs()<=.2)&~P.stale].copy(); raw["gap"],raw["prev_adj"]=raw.gap_raw,raw.prev; off=P[P.gap.abs()>=.02]
def run(C,m):
    s.MIN_ORDER=m; T=s.trades(s.plans(C),(.02,0,0)); g=sum(t["gross"] for t in T); c=sum(t["costs"] for t in T); return T,f"n={len(T):5d} after slippage {g:8.0f} ({g/sum(t['notional'] for t in T)*1e4:5.1f}bp) charges {c:7.0f} net {g-c:8.0f}"
print("old way (Angel close, all stocks, any order size)  ",(a:=run(raw,0))[1]); print("+ official gap (dividends, splits, holidays)       ",(b:=run(off,0))[1])
print("+ stocks on NSE tight bands kept out                ",(c:=run(off[~off.out],0))[1]); print("+ no order under Rs 15,000                          ",(e:=run(off[~off.out],15000.))[1])
A=[t for t in b[0]]; o=set(zip(P.date[P.out],P.sym[P.out])); X=[t for t in A if (t["date"],t["symbol"]) in o]; print("trades of the 2nd row in kept-out stocks:",len(X),round(sum(t["gross"] for t in X)),Counter(t["symbol"] for t in X).most_common(8), "by side",{k:round(sum(t["gross"] for t in X if t["side"]==k)) for k in (1,-1)}, {y:round(sum(t["gross"] for t in X if t["date"][:4]==y)) for y in ("2021","2022","2023","2024")})
print("order size:",[(l,sum(1 for t in c[0] if lo<=t["notional"]<hi),round(sum(t["gross"] for t in c[0] if lo<=t["notional"]<hi))) for l,lo,hi in (("<15k",0,15e3),(">=15k",15e3,1e9))])
