"""Pre-trade gate. Policy (decided on purpose, D-017):
  ENTRIES are CAUTIOUS: every input that is missing/unknown is a UNKNOWN check and UNKNOWN blocks. YES is only earned by evidence.
  EXITS are PERMISSIVE: reducing risk is never blocked by missing information (kill switch = exits only, PROMPT §2).
The gate returns a Decision whose reasons list every check, so a BLOCK always says exactly which input was missing or violated."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from src.core import clock
from src.core.tri import Check, Tri, all_of, confirm
from src.risk import limits
from src.strategies import registry

MAX_MARGIN_PCT = 0.50            # SPEC PROMPT §6
MAX_SPREAD_PCT_OF_PREMIUM = 0.10 # GUESS: PROMPT says "configured %", none configured and no bid/ask data to calibrate it


@dataclass
class EntryRequest:
    strategy_id: str
    mode: str
    now: datetime
    day_state: str = "UNKNOWN"                 # TRADING | CLOSED | UNKNOWN (calendar)
    kill_switch: bool | None = None
    capital: float | None = None
    max_loss_per_lot: float | None = None
    lots: int = 0
    open_positions: int | None = None
    day_pnl: float | None = None
    week_pnl: float | None = None
    equity: float | None = None
    peak_equity: float | None = None
    losses_in_row_today: int | None = None
    stop_loss: float | None = None
    naked_short: bool | None = None
    spread_pct_of_premium: float | None = None
    margin_used_pct: float | None = None
    same_view_open: bool | None = None
    underlying_in_fo_ban: bool | None = None   # no ban-list source exists yet => UNKNOWN => entries blocked (PROMPT §3)
    event_risk_ok: bool | None = None          # RBI/Budget/FOMC/election proximity; no event calendar yet => UNKNOWN (PROMPT §6)
    regime: str = "UNKNOWN"
    data_checks: list[Check] = field(default_factory=list)
    signals: list[Check] = field(default_factory=list)
    broker_session_ok: bool | None = None
    registry: dict | None = None


@dataclass
class Decision:
    allow: bool
    checks: list[Check]
    blocked_by: list[str]      # names of NO checks
    unknown: list[str]         # names of UNKNOWN checks (blocked because we do not know)


def _need(name: str, v, ok: bool, why_ok: str, why_bad: str, case: str = "D-017") -> Check:
    if v is None: return Check(name, Tri.UNKNOWN, "input missing", case=case)
    return Check(name, Tri.YES if ok else Tri.NO, why_ok if ok else why_bad, case=case)


def evaluate_entry(r: EntryRequest) -> Decision:
    c: list[Check] = []
    c.append(_need("kill_switch", r.kill_switch, r.kill_switch is False, "not set", "KILL_SWITCH is set: exits only", "D-017"))
    c.append(Check("trading_day", {"TRADING": Tri.YES, "CLOSED": Tri.NO}.get(r.day_state, Tri.UNKNOWN), f"calendar says {r.day_state}", case="D-005"))
    ph = clock.phase(r.now)
    c.append(Check("time_window", Tri.YES if ph == "ENTRY_WINDOW" else Tri.NO, f"phase {ph} (entries only 09:20-14:44 IST)", case="D-017"))
    c.append(registry.status_check(r.strategy_id, r.mode, r.registry))
    c.append(Check("regime", Tri.NO if r.regime == "UNKNOWN" else Tri.YES, f"regime {r.regime}: unclear regime => no trade (PROMPT §4)", case="D-017"))
    if r.mode == "LIVE":
        c.append(_need("broker_session", r.broker_session_ok, bool(r.broker_session_ok), "valid", "BROKER_UNAVAILABLE: stay PAPER", "D-008"))
    c.append(_need("capital_known", r.capital, bool(r.capital and r.capital > 0), "known", "capital must be positive", "D-008"))
    if r.capital and r.max_loss_per_lot:
        cap_lots = limits.max_lots(r.capital, r.max_loss_per_lot)
        c.append(Check("size_within_1pct_risk", Tri.YES if 0 < r.lots <= cap_lots else Tri.NO, f"{r.lots} lots vs allowed {cap_lots}", case="D-008"))
    else:
        c.append(Check("size_within_1pct_risk", Tri.UNKNOWN, "capital or max_loss_per_lot missing", case="D-008"))
    vals = (r.day_pnl, r.week_pnl, r.equity, r.peak_equity, r.losses_in_row_today, r.open_positions)
    if r.capital and None not in vals:
        h = limits.halt_reason(r.capital, r.day_pnl, r.week_pnl, r.peak_equity, r.equity, r.open_positions, r.losses_in_row_today)
        c.append(Check("risk_halts", Tri.NO if h else Tri.YES, h or "none hit", case="D-017"))
    else:
        c.append(Check("risk_halts", Tri.UNKNOWN, "pnl/equity/position state missing", case="D-017"))
    c.append(_need("stop_loss_defined", r.stop_loss, bool(r.stop_loss), "defined", "every position needs a stop", "D-017"))
    c.append(_need("no_naked_short", r.naked_short, r.naked_short is False, "hedged", "naked short option", "D-017"))
    c.append(_need("liquidity_spread", r.spread_pct_of_premium, (r.spread_pct_of_premium or 9) <= MAX_SPREAD_PCT_OF_PREMIUM,
                   "within limit", f"spread wider than {MAX_SPREAD_PCT_OF_PREMIUM:.0%} of premium", "D-015"))
    c.append(_need("margin_used", r.margin_used_pct, (r.margin_used_pct or 9) <= MAX_MARGIN_PCT, "within 50%", "margin cap", "D-017"))
    c.append(_need("distinct_view", r.same_view_open, r.same_view_open is False, "no duplicate view", "same directional view already open", "D-017"))
    c.append(_need("not_in_fo_ban", r.underlying_in_fo_ban, r.underlying_in_fo_ban is False, "not banned", "underlying is in the F&O ban list", "D-019"))
    c.append(_need("event_risk", r.event_risk_ok, bool(r.event_risk_ok), "no scheduled event risk", "event risk: halve size or stay out", "D-019"))
    c += r.data_checks
    c.append(confirm(r.signals, 2))
    t = all_of(c)
    return Decision(t is Tri.YES, c, [x.name for x in c if x.state is Tri.NO], [x.name for x in c if x.state is Tri.UNKNOWN])


def evaluate_exit(reason: str = "") -> Decision:
    return Decision(True, [Check("exit", Tri.YES, reason or "exits are never blocked by missing information", case="D-017")], [], [])
