import os
from src.core import cache


def test_hit_miss_and_invalidation_on_code_and_data(tmp_path):
    code = tmp_path / "c.py"; code.write_text("v1"); d = tmp_path / "d"; d.mkdir(); (d / "a.csv").write_text("123")
    calls = []; fn = lambda: calls.append(1) or {"x": len(calls)}
    k1 = cache.key("n", {"p": 1}, [str(code)], [str(d / "*.csv")]); root = str(tmp_path / "cache")
    assert cache.cached(k1, fn, root) == ({"x": 1}, False) and cache.cached(k1, fn, root) == ({"x": 1}, True)
    assert cache.key("n", {"p": 2}, [str(code)], [str(d / "*.csv")]) != k1            # param changed
    code.write_text("v2"); assert cache.key("n", {"p": 1}, [str(code)], [str(d / "*.csv")]) != k1   # code changed
    code.write_text("v1"); (d / "b.csv").write_text("1"); assert cache.key("n", {"p": 1}, [str(code)], [str(d / "*.csv")]) != k1  # data changed


def test_corrupt_cache_entry_is_a_miss_not_a_hit(tmp_path):
    root = str(tmp_path); os.makedirs(root, exist_ok=True); open(os.path.join(root, "k.json"), "w").write("{broken")
    assert cache.cached("k", lambda: {"ok": 1}, root) == ({"ok": 1}, False)


def test_unchanged_param_keeps_hit_when_unrelated_param_differs_per_leg(tmp_path):
    code = tmp_path / "c.py"; code.write_text("v"); root = str(tmp_path / "c"); n = []
    a = cache.key("leg", {"gate": None}, [str(code)], []); b = cache.key("leg", {"gate": "g1"}, [str(code)], [])
    cache.cached(a, lambda: n.append(1) or 1, root); cache.cached(b, lambda: n.append(1) or 2, root)
    b2 = cache.key("leg", {"gate": "g2"}, [str(code)], []); cache.cached(a, lambda: n.append(1) or 1, root); cache.cached(b2, lambda: n.append(1) or 3, root)
    assert len(n) == 3                                                                   # only the changed leg recomputed
