"""Three-valued logic. UNKNOWN is a first-class state and is never silently promoted to YES.
Incident this exists for: 29 HTTP-404 dates were treated as 'holidays' with no second source, and weekend
special sessions (2025-02-01, 2026-02-01, 2026-11-08) were never looked at: 'did not look' was recorded as
'nothing there' (docs/DECISIONS.md D-005)."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum


class Tri(str, Enum):
    YES = "YES"; NO = "NO"; UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Check:
    name: str
    state: Tri
    reason: str
    group: str = ""      # independence family (e.g. 'price', 'oi', 'vol'); used by confirm()
    case: str = ""       # id in docs/DECISIONS.md that justifies this check, or 'GUESS'

    def row(self) -> dict:
        return dict(name=self.name, state=self.state.value, reason=self.reason, group=self.group, case=self.case)


def all_of(checks: list[Check]) -> Tri:
    """NO beats UNKNOWN beats YES. An EMPTY list is UNKNOWN, never YES (nothing was checked)."""
    if not checks: return Tri.UNKNOWN
    if any(c.state is Tri.NO for c in checks): return Tri.NO
    if any(c.state is Tri.UNKNOWN for c in checks): return Tri.UNKNOWN
    return Tri.YES


def confirm(signals: list[Check], need: int = 2) -> Check:
    """Act only on >= `need` YES signals from DIFFERENT groups and no NO. Exactly one confirming group is
    UNKNOWN (route to a secondary check), not YES. Two YES from the same group count once.
    Incident: S1's single realised-vol filter dropped 64% of in-sample profit; S5's single VIX gate was
    indistinguishable from random subsets (p=0.33) (D-009)."""
    if any(s.state is Tri.NO for s in signals):
        return Check("confirmation", Tri.NO, "a signal disagrees: " + ",".join(s.name for s in signals if s.state is Tri.NO), case="D-009")
    yes_groups = {s.group or s.name for s in signals if s.state is Tri.YES}
    if len(yes_groups) >= need:
        return Check("confirmation", Tri.YES, f"{len(yes_groups)} independent groups agree: {sorted(yes_groups)}", case="D-009")
    return Check("confirmation", Tri.UNKNOWN, f"only {len(yes_groups)} independent confirming group(s), need {need}; needs secondary check", case="D-009")
