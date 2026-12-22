"""S21 data check asked for by the user: are fills on the wild days too good? Information only; S21 is already dropped.
Wild entry day = Nifty moved 2% or more that day, or its last 5 daily moves average 1.5% or more. Both are known at the close of entry.
Price noise = how far call minus put strays from the straight line it must follow across strikes (put-call parity), strikes within 6% of Nifty, both sides traded. It shows stale or mistimed closes; it is NOT a bid/ask spread."""
import numpy as np
from src.research import run_s21 as s

SP, CH = s.load(); D = [d for d in sorted(CH) if d in SP]; R = {b: SP[b] / SP[a] - 1 for a, b in zip(D, D[1:])}
wild = {d for i, d in enumerate(D) if i >= 5 and (abs(R[d]) >= .02 or np.mean([abs(R[x]) for x in D[i - 4:i + 1]]) >= .015)}


def noise(d, e):
    P, C = CH[d].get((e, "PE"), {}), CH[d].get((e, "CE"), {}); K = np.array([k for k in P if k in C and abs(k / SP[d] - 1) < .06 and P[k][1] > 0 and C[k][1] > 0])
    if len(K) < 8: return np.nan, len(K)
    y = np.array([C[k][0] - P[k][0] + k for k in K]); return float(np.percentile(abs(y - np.median(y)), 75)), len(K)


def line(x): x = np.array(x); return f"net {x.sum():8.0f} (t {x.mean() / x.std(ddof=1) * len(x) ** .5:5.2f}) worst {x.min():6.0f}"


if __name__ == "__main__":
    print(f"wild days {len(wild)} of {len(D)}")
    for n in ("put_20_4", "put_20_8", "condor_20_8"):
        v = s.GRID[n]; F = {t["entry"]: t for t in s.run(SP, CH, v, slip=0, floor=0)[0]}; W = [d for d in F if d in wild]; Q = [d for d in F if d not in wild]; print(f"\n{n}: {len(W)} wild entries, {len(Q)} calm")
        for lab, X in (("wild", W), ("calm", Q)):
            N = np.array([noise(d, F[d]["exp"])[0] for d in X]); cr = np.array([F[d]["credit"] / (s.LOT * SP[D[-1]] / F[d]["spot"]) for d in X]); vol = [CH[d][(F[d]["exp"], a)][x][1] for d in X for a, k, l in F[d]["legs"] for x in (k, l)]
            print(f"  {lab}: typical credit {np.median(cr):5.1f} points, price noise median {np.nanmedian(N):4.1f} / 95th pct {np.nanpercentile(N, 95):5.1f} points, noise bigger than the whole credit in {np.nanmean(N > cr):.0%} of weeks; median contracts {np.median(vol):.0f}, least {min(vol)}; net with free fills {sum(F[d]['net'] for d in X):.0f}")
        S = {x: {t["entry"]: t["net"] for t in s.run(SP, CH, v, slip=x, floor=.05)[0]} for x in (.01, .02, .05, .10, .20)}
        for c in (.01, .02, .05):
            for w in (.01, .05, .10, .20):
                if w >= c: print(f"  slippage calm {c:.0%}, wild {w:3.0%}: n={sum(d in S[w if d in wild else c] for d in F)} {line([S[w if d in wild else c][d] for d in F if d in S[w if d in wild else c]])} | wild weeks with no credit left, so not traded: {sum(d not in S[w] for d in W)}")
        z = {d: S[.01].get(d) for d in Q}; print("  calm entries only, 1% slippage:", line([x for x in z.values() if x is not None]))
        for d in W:
            if "2020-02-25" <= d <= "2020-04-30" or "2024-05-28" <= d <= "2024-06-14":
                t = F[d]; f = s.LOT * SP[D[-1]] / t["spot"]; legs = "; ".join(f"{a} {k:.0f}/{l:.0f} at {CH[d][(t['exp'], a)][k][0]}/{CH[d][(t['exp'], a)][l][0]} contracts {CH[d][(t['exp'], a)][k][1]}/{CH[d][(t['exp'], a)][l][1]}" for a, k, l in t["legs"]); nz = noise(d, t["exp"])
                print(f"   {d}>{t['exp']} Nifty that day {R[d]:+.1%} | {legs} | credit {t['credit'] / f:.1f} points, noise {nz[0]:.1f} on {nz[1]} strikes | net free fills {t['net']:.0f}, at 20% slippage {S[.20].get(d, float('nan')):.0f}")
    print("\nFORCED: every week is traded even when the slippage eats the whole credit (otherwise dearer fills make the crash losses disappear from the test)")
    for n in ("put_20_4", "put_20_8", "condor_15_8", "condor_20_8"):
        F = s.run(SP, CH, s.GRID[n], slip=0, floor=0)[0]; f = lambda t: s.LOT * SP[D[-1]] / t["spot"]; prem = lambda t: sum(CH[t["entry"]][(t["exp"], a)][x][0] for a, k, l in t["legs"] for x in (k, l)); hit = lambda t, x: t["net"] - max(x * prem(t), .05 * 2 * len(t["legs"])) * f(t)
        crash = [t for t in F if "2020-02-24" <= t["entry"] <= "2020-04-09"]
        for c, w in ((.01, .01), (.01, .05), (.01, .10), (.01, .20), (.02, .10), (.05, .10)):
            x = [hit(t, w if t["entry"] in wild else c) for t in F]; print(f"  {n:12s} calm {c:.0%}, wild {w:3.0%}: n={len(x)} {line(x)} | wild weeks {sum(hit(t, w) for t in F if t['entry'] in wild):8.0f} | March 2020 weeks ({len(crash)}) {sum(hit(t, w if t['entry'] in wild else c) for t in crash):8.0f}")
    V = {lab: np.median([CH[t["entry"]][(t["exp"], a)][x][1] for t in s.run(SP, CH, s.GRID["put_20_8"], slip=0, floor=0)[0] if lo <= t["entry"] <= hi for a, k, l in t["legs"] for x in (k, l)]) for lab, lo, hi in (("Dec 2019 to mid Feb 2020", "2019-12-01", "2020-02-15"), ("13 to 27 March 2020", "2020-03-13", "2020-03-27"))}; print("  typical contracts per leg, put_20_8:", V)
