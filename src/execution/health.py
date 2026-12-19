"""Health of everything we depend on but do not control, as tri-state checks (config/dependencies.yaml says what each failure means)."""
from __future__ import annotations
import datetime as dt, os, subprocess, yaml
from src.core import deps
from src.core.tri import Check, Tri


def settings(root: str = ".") -> dict: return yaml.safe_load(open(os.path.join(root, "config/settings.yaml")))


def unpushed_commits(root: str = ".") -> int | None:
    try:
        r = subprocess.run(["git", "rev-list", "--count", "@{u}..HEAD"], cwd=root, capture_output=True, text=True, timeout=10)
        return int(r.stdout.strip()) if r.returncode == 0 else None
    except Exception: return None


def checks(root: str = ".", today: dt.date | None = None, git_count=unpushed_commits) -> list[Check]:
    s, out = settings(root), []
    out.append(Check("mode", Tri.YES if s.get("MODE") == "PAPER" else Tri.UNKNOWN, f"MODE={s.get('MODE')} (only the human may enable LIVE)", case="D-008"))
    out.append(Check("capital_known", Tri.YES if s.get("capital_inr") else Tri.UNKNOWN, "capital_inr set" if s.get("capital_inr") else "capital_inr is null (human decision pending); no position may be sized", case="D-008"))
    out.append(Check("broker_configured", Tri.YES if s.get("broker") else Tri.NO, "broker set" if s.get("broker") else "BROKER_UNAVAILABLE: PAPER only", case="D-008"))
    cost = deps.get("cost_rates", os.path.join(root, "config/dependencies.yaml"))
    v = cost.get("verified_on")
    if not v: out.append(Check("costs_verified", Tri.UNKNOWN, "config/costs.yaml never verified against a broker charges page: results are COSTS_UNVERIFIED", case="D-010"))
    else:
        age = ((today or dt.date.today()) - dt.date.fromisoformat(str(v))).days
        out.append(Check("costs_verified", Tri.YES if age <= cost["max_age_days"] else Tri.NO, f"verified {age} days ago (max {cost['max_age_days']})", case="D-010"))
    out.append(Check("kill_switch", Tri.NO if os.path.exists(os.path.join(root, "state/KILL_SWITCH")) else Tri.YES,
                     "KILL_SWITCH present" if os.path.exists(os.path.join(root, "state/KILL_SWITCH")) else "not set", case="D-017"))
    n = git_count(root)
    out.append(Check("git_push_synced", Tri.UNKNOWN if n is None else (Tri.YES if n == 0 else Tri.NO),
                     "cannot determine (no upstream/git error)" if n is None else (f"{n} commits unpushed (push returned 403 for this identity; D-007)" if n else "in sync"), case="D-007"))
    return out
