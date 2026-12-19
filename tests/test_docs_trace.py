"""D-009/D-022 guard: documentation must not drift from code.
Every D-nnn used anywhere is defined; every referenced test exists; every decision has Incident/Decision/Guard."""
import ast, glob, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()

def _test_names(path):
    tree = ast.parse(_read(path))
    return {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}

def _refs(text):
    return set(re.findall(r"(tests/test_\w+\.py)::(\w+)", text))

def _check_refs(text):
    missing = []
    for f, name in sorted(_refs(text)):
        if not os.path.exists(os.path.join(ROOT, f)) or name not in _test_names(f):
            missing.append(f"{f}::{name}")
    return missing

def test_every_referenced_test_exists_in_decisions():
    assert _check_refs(_read("docs/DECISIONS.md")) == []

def test_every_referenced_test_exists_in_failure_modes():
    assert _check_refs(_read("docs/FAILURE_MODES.md")) == []

def test_every_decision_id_used_in_repo_is_defined():
    defined = set(re.findall(r"^#+\s*(D-\d{3})", _read("docs/DECISIONS.md"), re.M))
    used = set()
    for pat in ("src/**/*.py", "tests/*.py", "config/*.yaml"):
        for p in glob.glob(os.path.join(ROOT, pat), recursive=True):
            with open(p, encoding="utf-8") as f:
                used |= set(re.findall(r"\bD-\d{3}\b", f.read()))
    assert used - defined == set()

def test_every_decision_has_incident_decision_guard():
    text = _read("docs/DECISIONS.md")
    blocks = re.split(r"^(?=#+\s*D-\d{3})", text, flags=re.M)[1:]
    assert blocks
    bad = []
    for b in blocks:
        did = re.match(r"#+\s*(D-\d{3})", b).group(1)
        if not re.search(r"Incident \((OBSERVED|ANTICIPATED)\b", b): bad.append(did + ":incident")
        if "Decision:" not in b: bad.append(did + ":decision")
        if "Guard" not in b: bad.append(did + ":guard")
    assert bad == []
