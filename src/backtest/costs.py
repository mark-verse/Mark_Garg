"""Transaction-cost model for NSE F&O. Rates come from config/costs.yaml (UNVERIFIED
until refreshed from the broker's charges page). Pure function, no I/O."""
from __future__ import annotations


def charges(side: str, instrument: str, premium_or_price: float, qty: int, rates: dict) -> dict:
    """side: 'buy'|'sell'; instrument: 'option'|'future'. Turnover = price * qty.
    Returns each component and total in INR."""
    if side not in ("buy", "sell") or instrument not in ("option", "future"):
        raise ValueError("bad side/instrument")
    t = premium_or_price * qty
    p = instrument
    stt = t * rates[f"stt_{p}s_sell_pct"] / 100 if side == "sell" else 0.0
    exch = t * rates[f"exch_{p}s_pct"] / 100
    sebi = t * rates["sebi_per_crore"] / 1e7
    stamp = t * rates[f"stamp_{p}s_buy_pct"] / 100 if side == "buy" else 0.0
    brok = rates["brokerage_per_order"]
    gst = (brok + exch + sebi) * rates["gst_pct"] / 100
    out = dict(stt=stt, exchange=exch, sebi=sebi, stamp=stamp, brokerage=brok, gst=gst)
    out["total"] = sum(out.values())
    return out
