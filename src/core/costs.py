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


def equity_intraday_charges(side: str, price: float, qty: int, rates: dict) -> dict:
    """Cash-equity intraday (MIS) charges for ONE executed order. Rates UNVERIFIED (config/costs.yaml `eq_*`).
    Brokerage is the lower of a flat amount and a % of turnover. Returns components and total in INR."""
    if side not in ("buy", "sell"): raise ValueError("bad side")
    if price <= 0 or qty <= 0: raise ValueError("price and qty must be positive")
    t = price * qty
    brok = max(min(rates["eq_brokerage_per_order"], t * rates["eq_brokerage_pct"] / 100), rates.get("eq_brokerage_min_per_order", 0))
    stt = t * rates["eq_stt_sell_pct"] / 100 if side == "sell" else 0.0
    exch = t * rates["eq_exch_pct"] / 100
    sebi = t * rates["eq_sebi_per_crore"] / 1e7
    stamp = t * rates["eq_stamp_buy_pct"] / 100 if side == "buy" else 0.0
    gst = (brok + exch + sebi) * rates["gst_pct"] / 100
    out = dict(stt=stt, exchange=exch, sebi=sebi, stamp=stamp, brokerage=brok, gst=gst)
    out["total"] = sum(out.values())
    return out
