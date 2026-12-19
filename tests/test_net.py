"""Probe semantics with an injected runner (no network). Cases mirror real incidents D-005/D-006."""
import os
from src.core.net import probe

H = ["archives.example", "nsearchives.example"]


def runner(script, dst_bytes=b"x" * 2000):
    calls = []
    def run(url, dst, timeout):
        calls.append(url); code = script[min(len(calls) - 1, len(script) - 1)]
        if code == 200 and dst: open(dst, "wb").write(dst_bytes)
        return code
    run.calls = calls
    return run


def test_200_is_present():
    r = runner([200]); p = probe("/f", H, timeout=5, retries=3, runner=r, sleep=lambda s: None)
    assert p.state == "PRESENT" and len(r.calls) == 1


def test_404_is_absent_and_not_retried_on_that_host():
    r = runner([404, 404]); p = probe("/f", H, timeout=5, retries=3, runner=r, sleep=lambda s: None)
    assert p.state == "ABSENT" and len(r.calls) == 2          # one look per host, no retry burst after a definitive 404


def test_incident_primary_host_down_fallback_serves():
    r = runner([0, 0, 0, 200]); p = probe("/f", H, timeout=5, retries=3, runner=r, sleep=lambda s: None)   # D-006: nsearchives-style outage
    assert p.state == "PRESENT" and p.host == "nsearchives.example"


def test_all_hosts_erroring_is_unknown_never_absent():
    r = runner([0]); p = probe("/f", H, timeout=5, retries=2, runner=r, sleep=lambda s: None)
    assert p.state == "UNKNOWN" and p.tries == 4


def test_404_plus_other_host_erroring_is_absent_single_source_only():
    r = runner([404, 0]); p = probe("/f", H, timeout=5, retries=3, runner=r, sleep=lambda s: None)
    assert p.state == "ABSENT" and "second independent source" in p.detail


def test_truncated_body_is_not_trusted_and_leaves_no_partial_file(tmp_path):
    dst = str(tmp_path / "f.zip"); r = runner([200], dst_bytes=b"ab")
    p = probe("/f", ["h"], timeout=5, retries=2, dst=dst, min_bytes=100, runner=r, sleep=lambda s: None)
    assert p.state == "UNKNOWN" and not os.path.exists(dst)


def test_403_429_5xx_are_unknown():
    for code in (403, 429, 503):
        assert probe("/f", ["h"], timeout=5, retries=1, runner=runner([code]), sleep=lambda s: None).state == "UNKNOWN"
