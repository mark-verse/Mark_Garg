"""DIAGNOSIS ONLY (no rule is changed): splits P&L into true gross (raw market prices, no slippage), slippage, each charge, and net."""
import numpy as np
PARTS = ("brokerage", "stt", "exchange", "sebi", "stamp", "gst", "dp")


def block(lab, T):
    """T: dicts with gross0 (no slippage), slip, parts, net, date, stopped, and for stopped trades cf_net (result without the stop), hit (target reached later or None)."""
    g, s, n = (np.array([t[k] for t in T], float) for k in ("gross0", "slip", "net")); c = {p: sum(t["parts"].get(p, 0.0) for t in T) for p in PARTS}; ch = sum(c.values())
    assert abs(g.sum() - s.sum() - ch - n.sum()) < 1e-3 * max(1, abs(g).sum()), lab                     # gross - slippage - charges = net, always
    day = {}
    for t in T: day[t["date"]] = day.get(t["date"], 0) + t["gross0"]
    d = np.array(list(day.values())); tt = d.mean() / (d.std(ddof=1) / len(d) ** .5) if len(d) > 2 and d.std() > 0 else float("nan"); no = sum(t["notional"] for t in T)
    w, l = n[n > 0], n[n <= 0]; aw, al = (w.mean() if len(w) else 0), (l.mean() if len(l) else 0)
    out = dict(name=lab, n=len(T), gross=g.sum(), slip=s.sum(), charges=ch, net=n.sum(), t_gross=tt, g_bp=g.sum() / no * 1e4, c_bp=(s.sum() + ch) / no * 1e4, win_gross=(g > 0).mean(), win=(n > 0).mean(), aw=aw, al=al, payoff=aw / -al if al else np.nan, need=(-al / (aw - al)) if aw - al else np.nan, parts=c)
    S = [t for t in T if t["stopped"]]
    if S:
        cf = np.array([t["cf_net"] for t in S]); ac = np.array([t["net"] for t in S]); h = [t["hit"] for t in S if t.get("hit") is not None]; b = [t["back"] for t in S]
        out.update(stops=len(S), cf_win=int((cf > 0).sum()), hit=(sum(h), len(h)), back=sum(b), actual=ac.sum(), held=cf.sum(), cf_se=(cf - ac).std(ddof=1) * len(S) ** .5 if len(S) > 2 else np.nan)
    return out


HEAD = f"{'strategy':30s} {'trades':>6s} | {'GROSS':>9s} {'slippage':>8s} {'charges':>8s} {'NET':>9s} | {'gross t':>7s} {'gross bp':>8s} {'cost bp':>7s} | win gross/net | {'avg win':>7s} {'avg loss':>8s} ratio need"
SHEAD = f"{'strategy':30s} {'stops':>6s} share | winner if held | back to entry | target hit later | {'stopped P&L':>11s} {'if held':>9s} {'difference':>10s} (+/- 2se)"
def line(o): return f"{o['name']:30s} {o['n']:6d} | {o['gross']:9.0f} {-o['slip']:8.0f} {-o['charges']:8.0f} {o['net']:9.0f} | {o['t_gross']:7.2f} {o['g_bp']:8.1f} {o['c_bp']:7.1f} | {o['win_gross']:4.0%} / {o['win']:4.0%}   | {o['aw']:7.0f} {o['al']:8.0f} {o['payoff']:5.2f} {o['need']:4.0%}"
def sline(o):
    if "stops" not in o: return f"{o['name']:30s} no stop-loss exits"
    h = f"{o['hit'][0]:5d} ({o['hit'][0] / o['hit'][1]:4.0%})" if o["hit"][1] else "   no target"
    return f"{o['name']:30s} {o['stops']:6d}  {o['stops'] / o['n']:4.0%} | {o['cf_win']:6d} ({o['cf_win'] / o['stops']:4.0%}) | {o['back']:5d} ({o['back'] / o['stops']:4.0%}) | {h:>16s} | {o['actual']:11.0f} {o['held']:9.0f} {o['held'] - o['actual']:+10.0f} ({2 * o['cf_se']:.0f})"
def pline(o): return f"{o['name']:30s} " + " ".join(f"{p}={v:.0f}" for p, v in o["parts"].items() if v) + f" slippage={o['slip']:.0f}"
def report(O):
    print(HEAD); [print(line(o)) for o in O]; print("\n" + SHEAD); [print(sline(o)) for o in O]; print("\ncost detail (Rs)"); [print(pline(o)) for o in O]
