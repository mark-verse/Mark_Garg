"""One output shape for every outcome (success, partial, blocked, nothing-to-do, error). Consumers never
branch on 'which path ran': all keys are always present. Scope exclusions and UNKNOWNs are listed, never dropped."""
from __future__ import annotations
import json
from src.core.tri import Check, Tri

STATUSES = ("OK", "DEGRADED", "BLOCKED", "NOTHING_TO_DO", "ERROR")
EXIT_CODE = {"OK": 0, "NOTHING_TO_DO": 0, "DEGRADED": 10, "BLOCKED": 20, "ERROR": 30}
SCHEMA = 1


def make_report(kind: str, status: str, summary: str, *, run_at: str, data: dict | None = None,
                checks: list[Check] | None = None, excluded: list[str] | None = None,
                notify: list[str] | None = None) -> dict:
    if status not in STATUSES: raise ValueError(f"unknown status {status!r}")
    checks = checks or []
    return {
        "schema": SCHEMA, "kind": kind, "run_at": run_at, "status": status, "summary": summary,
        "data": data or {},
        "checks": [c.row() for c in checks],
        "unknowns": [c.name for c in checks if c.state is Tri.UNKNOWN],
        "failures": [c.name for c in checks if c.state is Tri.NO],
        "excluded": list(excluded or []),      # what this run did NOT cover, and why (never silent)
        "notify": list(notify or []),          # who must look at this
    }


def dumps(r: dict) -> str: return json.dumps(r, indent=1, sort_keys=True, default=str)
