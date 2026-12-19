"""Layers change at different speeds (D-018): foundation <- data/risk/strategies <- execution <- analytics; backtest/research are the experimental layer.
The stable layers must never import the experimental or presentation layers, so a research change cannot silently alter execution."""
import ast, glob, os

FORBID = {
    "core": {"data", "risk", "strategies", "execution", "backtest", "research", "analytics"},
    "data": {"risk", "strategies", "execution", "backtest", "research", "analytics"},
    "risk": {"execution", "backtest", "research", "analytics"},
    "strategies": {"execution", "backtest", "research", "analytics"},
    "execution": {"backtest", "research", "analytics"},
    "analytics.pnl": {"execution", "risk", "backtest", "research"},   # presentation reads files, never calls into the engine
}


def imports(path):
    out = set()
    for n in ast.walk(ast.parse(open(path).read())):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("src."): out.add(tuple(n.module.split(".")[1:]))
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.startswith("src."): out.add(tuple(a.name.split(".")[1:]))
    return out


def test_no_forbidden_imports():
    bad = []
    for path in glob.glob("src/**/*.py", recursive=True):
        parts = path[4:-3].split(os.sep); layer = parts[0]
        key = ".".join(parts[:2]) if ".".join(parts[:2]) in FORBID else layer
        for imp in imports(path):
            if key in FORBID and imp[0] in FORBID[key]: bad.append(f"{path} imports src.{'.'.join(imp)}")
    assert bad == [], bad


def test_data_layer_fetchers_only_use_core_and_data():
    for path in glob.glob("src/data/*.py"):
        for imp in imports(path): assert imp[0] in ("core", "data"), (path, imp)
