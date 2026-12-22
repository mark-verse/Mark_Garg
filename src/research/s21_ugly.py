"""S21, information only: the ugly weeks at clean prices, the weeks the test had to skip, and the open position valued at the close of 4 June 2024."""
from src.research import run_s21 as s
from src.research.s21_checks import CH, SP, clean

now = SP[max(d for d in CH if d in SP)]
for n in ("put_20_4", "put_20_8", "condor_20_4", "condor_20_8"):
    T, _ = s.run(SP, CH, s.GRID[n]); F, _ = s.run(SP, CH, s.GRID[n], slip=0, floor=0); C, _ = s.run(SP, CH, s.GRID[n], choose=clean); have = {t["entry"] for t in T}
    print(n, "| skipped at 5% slippage, result at zero slippage:", [(t["entry"], t["exp"], f"Nifty {t['move']:+.1%}", round(t["net"])) for t in F if t["entry"] not in have])
    print("   five worst:", [(t["entry"], t["exp"], f"{t['move']:+.1%}", round(t["net"]), "cap", round(t["cap"])) for t in sorted(T, key=lambda t: t["net"])[:5]])
    for t in C:
        if t["entry"] != "2024-05-31": continue
        q = now / t["spot"] * s.LOT; val = lambda d: sum(CH[d][(t["exp"], a)][k][0] - CH[d][(t["exp"], a)][l][0] for a, k, l in t["legs"])
        print("   election week, clean prices:", t["legs"], "credit", round(t["credit"]), "cap", round(t["cap"]), "| profit on paper at each close:", {d: (round(SP[d]), round(t["credit"] - val(d) * q)) for d in ("2024-06-03", "2024-06-04", "2024-06-05")}, "| at expiry", round(t["net"]))
