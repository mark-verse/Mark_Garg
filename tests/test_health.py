"""Health checks over things we do not control. Synthetic roots; no network, no git."""
import datetime as dt, os, shutil, yaml
from src.core.tri import Tri
from src.execution import health


def root(tmp_path, **settings):
    os.makedirs(tmp_path / "config")
    for f in ("dependencies.yaml",): shutil.copy("config/" + f, tmp_path / "config" / f)
    (tmp_path / "config/settings.yaml").write_text(yaml.safe_dump({**yaml.safe_load(open("config/settings.yaml")), **settings}))
    return str(tmp_path)


def by(cs): return {c.name: c for c in cs}


def test_incident_d007_unpushed_commits_are_visible_not_fatal_and_unknown_upstream_is_unknown(tmp_path):
    r = root(tmp_path)
    assert by(health.checks(r, git_count=lambda _: 8))["git_push_synced"].state is Tri.NO
    assert by(health.checks(r, git_count=lambda _: 0))["git_push_synced"].state is Tri.YES
    assert by(health.checks(r, git_count=lambda _: None))["git_push_synced"].state is Tri.UNKNOWN


def test_incident_d008_null_capital_is_unknown_and_missing_broker_is_no(tmp_path):
    c = by(health.checks(root(tmp_path / "n", capital_inr=None, broker=None), git_count=lambda _: 0))   # explicit: hermetic, never reads the live capital setting
    assert c["capital_known"].state is Tri.UNKNOWN and c["broker_configured"].state is Tri.NO
    c = by(health.checks(root(tmp_path / "x", capital_inr=500000, broker="dhan"), git_count=lambda _: 0))
    assert c["capital_known"].state is Tri.YES and c["broker_configured"].state is Tri.YES


def test_incident_d010_unverified_costs_are_unknown_and_stale_costs_are_no(tmp_path):
    r = root(tmp_path); assert by(health.checks(r, git_count=lambda _: 0))["costs_verified"].state is Tri.UNKNOWN
    d = yaml.safe_load(open(f"{r}/config/dependencies.yaml")); d["cost_rates"]["verified_on"] = "2026-10-01"; open(f"{r}/config/dependencies.yaml", "w").write(yaml.safe_dump(d))
    assert by(health.checks(r, dt.date(2026, 12, 20), lambda _: 0))["costs_verified"].state is Tri.NO
    assert by(health.checks(r, dt.date(2026, 10, 20), lambda _: 0))["costs_verified"].state is Tri.YES


def test_live_mode_is_never_reported_healthy(tmp_path):
    assert by(health.checks(root(tmp_path, MODE="LIVE"), git_count=lambda _: 0))["mode"].state is Tri.UNKNOWN


def test_kill_switch_file_is_detected(tmp_path):
    r = root(tmp_path); os.makedirs(tmp_path / "state"); (tmp_path / "state/KILL_SWITCH").write_text("x")
    assert by(health.checks(r, git_count=lambda _: 0))["kill_switch"].state is Tri.NO
