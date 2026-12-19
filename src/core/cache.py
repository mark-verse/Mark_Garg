"""Delta cache: expensive work is recomputed only if something it depends on changed (D-011).
Key = sha1 of (name, params, CODE content hash, DATA manifest). A changed gate threshold re-runs only the gated leg; changed
data or changed engine code invalidates everything that depended on it. Corrupt/partial cache files are treated as a miss, never as a hit."""
from __future__ import annotations
import glob, hashlib, json, os
from typing import Callable

ROOT = "state/cache"


def file_hash(paths: list[str]) -> str:
    h = hashlib.sha1()
    for p in sorted(paths):
        h.update(p.encode()); h.update(open(p, "rb").read())
    return h.hexdigest()


def data_manifest(pattern: str) -> str:
    """Cheap fingerprint of a data store: names + sizes (not mtimes, which change on copy/checkout)."""
    h = hashlib.sha1()
    for p in sorted(glob.glob(pattern)):
        h.update(f"{os.path.basename(p)}:{os.path.getsize(p)};".encode())
    return h.hexdigest()


def key(name: str, params: dict, code: list[str], data: list[str]) -> str:
    blob = json.dumps([name, params, file_hash(code), [data_manifest(d) for d in data]], sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


def cached(k: str, fn: Callable[[], object], root: str = ROOT) -> tuple[object, bool]:
    path = os.path.join(root, k + ".json")
    if os.path.exists(path):
        try: return json.load(open(path)), True
        except Exception: pass                               # corrupt entry => recompute
    val = fn()
    os.makedirs(root, exist_ok=True); tmp = path + ".tmp"
    json.dump(val, open(tmp, "w"), default=str); os.replace(tmp, path)
    return val, False
