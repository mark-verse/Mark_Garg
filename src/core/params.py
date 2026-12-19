"""Parameter ledger loader. Refuses ledgers where a value has no stated basis (an unexamined assumption must be visible as GUESS)."""
from __future__ import annotations
import yaml

STATUSES = ("SPEC", "EVIDENCED", "GUESS")


def load(path: str = "config/parameters.yaml") -> dict: return yaml.safe_load(open(path))


def validate(p: dict) -> list[str]:
    bad = []
    for k, e in p.items():
        if e.get("status") not in STATUSES: bad.append(f"{k}: status must be one of {STATUSES}")
        if not e.get("basis"): bad.append(f"{k}: no basis (name the case or mark it a GUESS with why)")
        if not e.get("case"): bad.append(f"{k}: no case id")
        if e.get("status") == "GUESS" and not e.get("review_when"): bad.append(f"{k}: a GUESS must say what observation replaces it (review_when)")
        if "value" not in e: bad.append(f"{k}: no value")
    return bad


def get(name: str, path: str = "config/parameters.yaml"):
    return load(path)[name]["value"]


def guesses_in_effect(path: str = "config/parameters.yaml") -> dict:
    g = sorted(k for k, e in load(path).items() if e.get("status") == "GUESS")
    return {"count": len(g), "ids": g}
