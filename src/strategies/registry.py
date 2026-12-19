"""Strategy registry reader. Missing/unknown/invalid status => not tradable (default-deny, D-014)."""
from __future__ import annotations
import yaml
from src.core.tri import Check, Tri

VALID = ("RESEARCH", "BACKTESTED", "PAPER", "LIVE_CANDIDATE", "LIVE", "REJECTED", "NOT_VALIDATED", "DISABLED")
TRADABLE = {"PAPER": ("PAPER",), "LIVE_CANDIDATE": ("PAPER", "LIVE"), "LIVE": ("PAPER", "LIVE")}


def load(path: str = "strategies/registry.yaml") -> dict:
    return yaml.safe_load(open(path)) or {}


def status_check(sid: str, mode: str, reg: dict | None = None) -> Check:
    reg = load() if reg is None else reg
    if sid not in reg: return Check("strategy_status", Tri.UNKNOWN, f"strategy {sid!r} is not in the registry", case="D-014")
    st = reg[sid].get("status")
    if st not in VALID: return Check("strategy_status", Tri.UNKNOWN, f"{sid} has invalid status {st!r}", case="D-014")
    if mode in TRADABLE.get(st, ()): return Check("strategy_status", Tri.YES, f"{sid} is {st}", case="D-014")
    return Check("strategy_status", Tri.NO, f"{sid} is {st}: not allowed to open positions in {mode}", case="D-014")


def enabled(mode: str, reg: dict | None = None) -> list[str]:
    reg = load() if reg is None else reg
    return [s for s, e in reg.items() if mode in TRADABLE.get(e.get("status"), ())]
