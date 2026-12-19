"""Dependency registry loader + validation. A dependency without timeout, retries, fallback, safe default,
notify target and a case id is a registry error: it must not be possible to add an external input without
deciding in advance what happens when it fails."""
from __future__ import annotations
import yaml

REQUIRED = ("kind", "timeout_s", "retries", "fallback", "safe_default", "notify", "case")
SAFE = ("BLOCK", "HOLD", "DEGRADE", "PAPER_ONLY")


def load(path: str = "config/dependencies.yaml") -> dict:
    return yaml.safe_load(open(path))


def get(name: str, path: str = "config/dependencies.yaml") -> dict:
    d = load(path)
    if name not in d: raise KeyError(f"dependency {name!r} is not registered (register it before relying on it)")
    return d[name]


def validate(d: dict) -> list[str]:
    bad = []
    for name, e in d.items():
        for k in REQUIRED:
            if k not in e or e[k] in (None, ""): bad.append(f"{name}: missing {k}")
        if e.get("safe_default") not in SAFE: bad.append(f"{name}: safe_default must be one of {SAFE}")
    return bad
