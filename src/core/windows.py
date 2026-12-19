"""IS/OOS partition. A trade that enters in-sample but expires out-of-sample belongs to NEITHER window (its P&L is decided by OOS
data) and is returned separately so nobody can lose it silently. Incident D-003: the 2025-12-31 entry (expiry 2026-01-06) leaked OOS data into IS."""
from __future__ import annotations


def partition(trades: list[dict], is_end: str, data_end: str | None = None) -> dict[str, list[dict]]:
    """is: entry and expiry <= is_end | oos: entry > is_end and settled by data_end | straddling: enters IS, expires OOS |
    unsettled: expiry beyond the last data day (outcome not yet known; not a loss, not a win)."""
    out = {"is": [], "oos": [], "straddling": [], "unsettled": []}
    for t in trades:
        if data_end and t["expiry"] > data_end: out["unsettled"].append(t)
        elif t["entry"] <= is_end and t["expiry"] <= is_end: out["is"].append(t)
        elif t["entry"] > is_end: out["oos"].append(t)
        else: out["straddling"].append(t)
    return out
