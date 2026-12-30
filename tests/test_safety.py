"""Guards for rules that must never break: no order-placing code, no secrets in git. (Idea from the m_daily project's tests.)"""
import pathlib, re, subprocess
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ORDERING = re.compile(r"place_?order|modify_?order|cancel_?order|order/v\d/(place|modify|cancel)|secure/angelbroking/order|gtt/v\d/(createRule|modifyRule|cancelRule)", re.I)
SECRET_FILES = re.compile(r"(^|/)(\.env(?!\.example)[^/]*|[^/]*service[-_]account[^/]*\.json|[^/]*\.(pem|key|p12))$", re.I)


def tracked():
    return subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()


def test_there_is_no_order_code_or_order_address():
    code = [p for p in tracked() if p.endswith((".py", ".yaml", ".yml", ".sh")) and not p.startswith("tests/")]
    assert len(code) > 20
    assert [p for p in code if ORDERING.search((ROOT / p).read_text(encoding="utf-8", errors="replace"))] == []


def test_no_secret_file_is_in_git():
    assert [p for p in tracked() if SECRET_FILES.search(p)] == []


@pytest.mark.skipif(not (ROOT / ".env").exists(), reason="no credentials here")
def test_no_credential_value_is_written_into_any_file():
    # values under 6 characters (the 4-digit PIN) match numbers in data files by chance, so they cannot be checked this way
    vals = {k: v.strip().strip("\"'") for k, v in (l.split("=", 1) for l in (ROOT / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))}
    long = {k: v for k, v in vals.items() if len(v) >= 6}
    found = sorted({(k, p) for p in tracked() if (ROOT / p).is_file() for text in [(ROOT / p).read_bytes()] for k, v in long.items() if v.encode() in text})
    assert [f"{k} in {p}" for k, p in found] == []
