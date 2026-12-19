"""Daily runner: python -m src.execution.runner [--date YYYY-MM-DD].  Deterministic. Always returns the SAME report shape and
always appends one line to state/run_log.jsonl (so 'ran and did nothing' is distinguishable from 'did not run').
Status precedence: ERROR > BLOCKED > DEGRADED (any check not YES) > NOTHING_TO_DO > OK. 'Nothing to do' is only claimed when every
check is YES; with unknowns present the status says DEGRADED even if no trade was possible, so unknown never reads as fine (D-002/D-017)."""
from __future__ import annotations
import datetime as dt, importlib, json, os, sys
from dataclasses import dataclass, field
from src.core import cache, clock
from src.core.report import EXIT_CODE, dumps, make_report
from src.core.tri import Check, Tri
from src.data import calendar as cal, quality as q
from src.execution import health
from src.execution.paper import Order, PaperBroker
from src.risk.gate import EntryRequest, evaluate_entry
from src.strategies import registry

EXCLUDED_ALWAYS = [
    "BSE/SENSEX not covered: every dataset is NSE (PROMPT lists SENSEX weekly expiry)",
    "intraday bars, bid/ask and implied volatility absent: strategies needing them are INSUFFICIENT DATA, not zero-edge",
    "F&O ban list and event calendar have no source: both are UNKNOWN gate inputs, so entries stay blocked",
    "fo_idx holds NIFTY/BANKNIFTY only; fo_all/fo_fut hold options within 35% strike / 60d expiry and STF/IDF respectively",
    "unrealised PnL is not computed (no mark source): shown as UNKNOWN, never 0",
]
PROTECTED = {"mode", "now", "day_state", "kill_switch", "capital", "data_checks", "registry", "regime", "broker_session_ok",
             "open_positions", "day_pnl", "week_pnl", "equity", "peak_equity", "losses_in_row_today", "strategy_id"}


@dataclass
class Plan:
    """GUESS (D-020): this interface is unproven until the first validated strategy exists; revise then. A strategy supplies the order and
    its own evidence; it can never supply runner-owned fields (kill switch, calendar, capital, account state, data checks)."""
    order: Order
    overrides: dict = field(default_factory=dict)


def _loader(sid: str):
    try: return importlib.import_module(f"src.strategies.{sid.lower()}")
    except ModuleNotFoundError: return None


def account_state(rows: list[dict], capital: float | None, today: dt.date) -> dict:
    closed = [r for r in rows if r["trade_id"].endswith("-X") and r["net_pnl"]]
    pnl = lambda rs: sum(float(r["net_pnl"]) for r in rs)
    wk0 = today - dt.timedelta(days=today.weekday())
    day = [r for r in closed if r["date"] == today.isoformat()]; wk = [r for r in closed if dt.date.fromisoformat(r["date"]) >= wk0]
    eq, peak, cum = (capital or 0.0), (capital or 0.0), 0.0
    for r in sorted(closed, key=lambda r: r["exit_time"]):
        cum += float(r["net_pnl"]); eq = (capital or 0.0) + cum; peak = max(peak, eq)
    streak = 0
    for r in sorted(day, key=lambda r: r["exit_time"], reverse=True):
        if float(r["net_pnl"]) < 0: streak += 1
        else: break
    return dict(day_pnl=pnl(day), week_pnl=pnl(wk), equity=eq, peak_equity=peak, losses_in_row_today=streak)


def _data_checks(rows: dict, now: dt.datetime, root: str, use_cache: bool) -> list[Check]:
    today = now.date(); out = [q.coverage(s, rows, today, root) for s in q.STORE_PATH] + [q.freshness(rows, today, root)]
    def cc(name, fn, pattern):
        if not use_cache: return fn(root)
        k = cache.key(name, {}, [os.path.join(root, "src/data/quality.py")], [os.path.join(root, pattern), os.path.join(root, "data/raw/ind/2*.csv")])
        v, _ = cache.cached(k, lambda: fn(root).row(), os.path.join(root, cache.ROOT))
        return v if isinstance(v, Check) else Check(v["name"], Tri(v["state"]), v["reason"], v["group"], v["case"])
    out += [cc("lot_invariants", q.lot_invariants, "data/raw/fo_idx/2*.csv"), cc("price_crosscheck", q.price_crosscheck, "data/raw/fo_idx/2*.csv")]
    return out


def _refresh(now: dt.datetime, root: str) -> list[Check]:
    """Delta refresh: probe only calendar days that are not yet confirmed, then download only missing store-days. A failure is an UNKNOWN check."""
    from src.data import build_calendar, sync
    try:
        cwd = os.getcwd(); os.chdir(root)
        try:
            old = cal.read(); start = dt.date.fromisoformat(min(old)) if old else now.date() - dt.timedelta(days=30)
            rows, info = cal.build(start, now.date(), now.date(), build_calendar.probe_fn, build_calendar.local_has, old, 4, now.isoformat(timespec="seconds"))
            cal.write(rows); rep = sync.run(now.date())
        finally: os.chdir(cwd)
        return [Check("refresh", Tri.YES if rep["status"] in ("OK", "NOTHING_TO_DO") else Tri.UNKNOWN, f"calendar probed {info['probed']}, sync: {rep['summary']}", case="D-011")]
    except Exception as e:
        return [Check("refresh", Tri.UNKNOWN, f"refresh failed ({type(e).__name__}: {e}); continuing with existing data, labelled", case="D-011")]


def run_day(now: dt.datetime, root: str = ".", *, loader=_loader, git_count=health.unpushed_commits, use_cache: bool = True,
            write_log: bool = True, refresh: bool = False, journal: str | None = None, rates: dict | None = None) -> dict:
    now = clock.to_ist(now); today = now.date(); notes, trades, blocked, actions = [], 0, [], []
    refresh_note = []
    try:
        if refresh:
            refresh_note = _refresh(now, root)
        rows = cal.read(os.path.join(root, "data/ref/holidays.csv")); day_state = cal.state_of(today, rows)
        hc = health.checks(root, today, git_count); dc = _data_checks(rows, now, root, use_cache)
        s = health.settings(root); capital = s.get("capital_inr"); mode = s.get("MODE", "PAPER")
        reg = registry.load(os.path.join(root, "strategies/registry.yaml")); enabled = registry.enabled(mode, reg)
        checks = hc + dc + refresh_note + [Check("trading_day", {"TRADING": Tri.YES, "CLOSED": Tri.YES}.get(day_state, Tri.UNKNOWN),
                                  f"calendar: {day_state}", case="D-005")]
        reason = "market closed" if day_state == "CLOSED" else ("calendar UNKNOWN for today" if day_state == "UNKNOWN" else "")
        if day_state == "TRADING" and not enabled:
            reason = "no strategy is eligible to trade: " + ", ".join(f"{k}={v['status']}" for k, v in reg.items())
        elif day_state == "TRADING" and enabled:
            import yaml
            rates = rates or yaml.safe_load(open(os.path.join(root, "config/costs.yaml")))
            broker = PaperBroker(journal or os.path.join(root, "journal/trades.csv"), rates, slippage_pct=0.05, mode=mode,
                                 kill_switch_path=os.path.join(root, "state/KILL_SWITCH"))
            acct = account_state(broker.rows(), capital, today)
            for sid in enabled:
                mod = loader(sid)
                if mod is None: raise RuntimeError(f"registry marks {sid} {reg[sid]['status']} but src/strategies/{sid.lower()}.py does not exist")
                for plan in mod.plan(dict(now=now, root=root)):
                    bad = PROTECTED & set(plan.overrides)
                    if bad: raise RuntimeError(f"{sid} tried to override runner-owned fields {sorted(bad)}")
                    req = EntryRequest(strategy_id=sid, mode=mode, now=now, day_state=day_state, kill_switch=os.path.exists(os.path.join(root, "state/KILL_SWITCH")), capital=capital, data_checks=dc,
                                       open_positions=len(broker.open_positions()), registry=reg, **acct, **plan.overrides)
                    dec = evaluate_entry(req)
                    res = broker.enter(plan.order, dec, now) if dec.allow else None
                    if res and res.status == "FILLED": trades += 1; actions.append(f"{sid}: {res.trade_id}")
                    else: blocked.append(dict(strategy=sid, key=plan.order.key, blocked_by=dec.blocked_by, unknown=dec.unknown, broker=res.reason if res else ""))
            checks += broker.reconcile()
        bad = [c for c in checks if c.state is not Tri.YES]
        status = "BLOCKED" if blocked else ("DEGRADED" if bad else ("OK" if trades else "NOTHING_TO_DO"))
        summary = f"{today} {day_state}: {trades} trades placed, {len(blocked)} blocked" + (f"; {reason}" if reason else "") + (f"; {len(bad)} checks not YES" if bad else "")
        from src.core.params import guesses_in_effect
        rep = make_report("daily_run", status, summary, run_at=now.isoformat(timespec="seconds"),
                          data=dict(date=today.isoformat(), mode=mode, day_state=day_state, phase=clock.phase(now), enabled=enabled, trades_placed=trades,
                                    actions=actions, blocked=blocked, reason=reason, guesses_in_effect=guesses_in_effect(os.path.join(root, "config/parameters.yaml"))),
                          checks=checks, excluded=EXCLUDED_ALWAYS + [f"calendar days still UNKNOWN: {[k for k,r in rows.items() if r['state']=='UNKNOWN']}"],
                          notify=(["state/ALERTS.md"] if bad else []))
    except Exception as e:                                   # failure is a report, not a crash: same shape, status ERROR
        rep = make_report("daily_run", "ERROR", f"{type(e).__name__}: {e}", run_at=now.isoformat(timespec="seconds"),
                          data=dict(date=today.isoformat(), trades_placed=0), excluded=EXCLUDED_ALWAYS, notify=["state/ALERTS.md"])
    if write_log:
        os.makedirs(os.path.join(root, "state"), exist_ok=True)
        with open(os.path.join(root, "state/run_log.jsonl"), "a") as f:
            f.write(json.dumps(dict(date=today.isoformat(), run_at=rep["run_at"], status=rep["status"], summary=rep["summary"], source="runner",
                                    trades_placed=rep["data"].get("trades_placed", 0), unknowns=rep["unknowns"], failures=rep["failures"])) + "\n")
        if rep["notify"]:
            with open(os.path.join(root, "state/ALERTS.md"), "a") as f:
                f.write(f"- {rep['run_at']} {rep['status']}: {rep['summary']} | unknown={rep['unknowns']} failed={rep['failures']}\n")
    return rep


if __name__ == "__main__":
    d = dt.datetime.fromisoformat(sys.argv[sys.argv.index("--date") + 1]).replace(tzinfo=clock.IST) if "--date" in sys.argv else clock.ist_now()
    r = run_day(d, refresh="--refresh" in sys.argv); print(dumps(r)); sys.exit(EXIT_CODE[r["status"]])
