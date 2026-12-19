"""Deterministic paper broker + append-only journal (PROMPT §8). Defence in depth: the broker re-checks the kill switch, the
stop-loss and the rate limit even though the gate already did (a bug in one must not open risk). Journal rows are NEVER edited;
a close is a new row 'ID-X' that references the open row. Retries are idempotent: the same idempotency key never writes twice."""
from __future__ import annotations
import csv, hashlib, os, time
from dataclasses import dataclass, field
from datetime import datetime
from src.core.costs import charges
from src.core.tri import Check, Tri
from src.risk.gate import Decision

HEADER = ["trade_id", "date", "mode", "strategy", "underlying", "instruments", "side", "qty", "lots", "entry_time", "entry_price",
          "exit_time", "exit_price", "gross_pnl", "charges", "net_pnl", "R_multiple", "regime", "plan_followed", "notes"]
MAX_ORDERS_PER_SEC = 2     # SPEC PROMPT §2


@dataclass
class Leg:
    side: str            # BUY | SELL
    instrument: str      # 'option' | 'future' (selects the charge schedule)
    price: float         # reference price (before modelled slippage)


@dataclass
class Order:
    key: str             # idempotency key chosen by the strategy (e.g. plan id)
    strategy: str
    underlying: str
    legs: list[Leg]
    side: str            # BUY (debit) | SELL (credit): the net direction of the package
    lots: int
    lot_size: int
    net_price: float     # net package price per unit at reference
    stop_loss: float | None
    max_loss_per_unit: float | None = None
    regime: str = "UNKNOWN"


@dataclass
class Result:
    status: str          # FILLED | REJECTED | DUPLICATE_IGNORED
    reason: str
    trade_id: str = ""
    checks: list[Check] = field(default_factory=list)


class PaperBroker:
    def __init__(self, journal: str, rates: dict, slippage_pct: float, kill_switch_path: str = "state/KILL_SWITCH",
                 mode: str = "PAPER", clock=time.monotonic):
        self.journal, self.rates, self.slip, self.kill, self.mode, self.clock = journal, rates, slippage_pct, kill_switch_path, mode, clock
        self._stamps: list[float] = []
        self._init()

    def _init(self) -> None:
        if not os.path.exists(self.journal) or os.path.getsize(self.journal) == 0:
            os.makedirs(os.path.dirname(self.journal) or ".", exist_ok=True)
            with open(self.journal, "w", newline="") as f: csv.writer(f).writerow(HEADER)
        else:
            with open(self.journal) as f:
                if next(csv.reader(f)) != HEADER: raise ValueError("journal header mismatch: refusing to append to an unrecognised file")

    def rows(self) -> list[dict]: return list(csv.DictReader(open(self.journal)))

    def _append(self, row: dict) -> None:
        with open(self.journal, "a", newline="") as f:
            csv.DictWriter(f, fieldnames=HEADER).writerow({k: row.get(k, "") for k in HEADER}); f.flush(); os.fsync(f.fileno())

    @staticmethod
    def trade_id(o: Order, day: str) -> str:
        return "T" + hashlib.sha1(f"{day}|{o.strategy}|{o.key}".encode()).hexdigest()[:10]

    def _rate_ok(self) -> bool:
        t = self.clock(); self._stamps = [s for s in self._stamps if t - s < 1.0]
        if len(self._stamps) >= MAX_ORDERS_PER_SEC: return False
        self._stamps.append(t); return True

    def _leg_costs(self, legs: list[Leg], qty: int, flip: bool) -> float:
        tot = 0.0
        for l in legs:
            side = ("BUY" if l.side == "SELL" else "SELL") if flip else l.side
            px = l.price * (1 + self.slip) if side == "BUY" else l.price * (1 - self.slip)
            tot += charges(side.lower(), l.instrument, px, qty, self.rates)["total"]
        return tot

    def enter(self, o: Order, decision: Decision, now: datetime) -> Result:
        day = now.date().isoformat(); tid = self.trade_id(o, day)
        if any(r["trade_id"] == tid for r in self.rows()):
            return Result("DUPLICATE_IGNORED", "same idempotency key already journaled", tid)
        if os.path.exists(self.kill): return Result("REJECTED", "KILL_SWITCH present: exits only", tid)
        if not decision.allow: return Result("REJECTED", f"gate: blocked_by={decision.blocked_by} unknown={decision.unknown}", tid, decision.checks)
        if not o.stop_loss: return Result("REJECTED", "no stop-loss on order", tid)
        if o.lots <= 0 or o.lot_size <= 0: return Result("REJECTED", "non-positive size", tid)
        if not self._rate_ok(): return Result("REJECTED", f"rate limit {MAX_ORDERS_PER_SEC}/s", tid)
        qty = o.lots * o.lot_size
        fill = o.net_price * (1 - self.slip) if o.side == "SELL" else o.net_price * (1 + self.slip)
        ch = self._leg_costs(o.legs, qty, flip=False)
        self._append(dict(trade_id=tid, date=day, mode=self.mode, strategy=o.strategy, underlying=o.underlying,
                          instruments="+".join(f"{l.side}:{l.instrument}" for l in o.legs), side=o.side, qty=qty, lots=o.lots,
                          entry_time=now.isoformat(timespec="seconds"), entry_price=round(fill, 4), charges=round(ch, 2),
                          regime=o.regime, plan_followed="Y", notes=f"fill modelled: slippage {self.slip:.1%} (GUESS); stop {o.stop_loss}; maxloss/unit {o.max_loss_per_unit}"))
        return Result("FILLED", "journaled", tid)

    def open_positions(self) -> list[dict]:
        rows = self.rows(); closed = {r["notes"].split("closes:")[1].split(";")[0] for r in rows if "closes:" in r["notes"]}
        return [r for r in rows if not r["trade_id"].endswith("-X") and r["trade_id"] not in closed]

    def close(self, trade_id: str, exit_net_price: float, exit_leg_prices: list[float], now: datetime) -> Result:
        """Exits are never blocked by gate/kill switch/rate limit (PROMPT §2: kill switch = exits only).
        exit_leg_prices are the reference prices of the legs, in the SAME order as the entry legs (instruments column)."""
        op = next((r for r in self.open_positions() if r["trade_id"] == trade_id), None)
        if op is None: return Result("REJECTED", "no such open position (already closed or unknown id)", trade_id)
        legs = [(p.split(":")[0], p.split(":")[1]) for p in op["instruments"].split("+")]
        if len(exit_leg_prices) != len(legs): return Result("REJECTED", f"need {len(legs)} exit leg prices, got {len(exit_leg_prices)}", trade_id)
        qty = int(op["qty"]); entry = float(op["entry_price"])
        fill = exit_net_price * (1 + self.slip) if op["side"] == "SELL" else exit_net_price * (1 - self.slip)
        gross = (entry - fill) * qty if op["side"] == "SELL" else (fill - entry) * qty
        ex_ch = self._leg_costs([Leg(side, ins, px) for (side, ins), px in zip(legs, exit_leg_prices)], qty, flip=True)
        ch = float(op["charges"]) + ex_ch; net = gross - ch
        self._append(dict(trade_id=trade_id + "-X", date=now.date().isoformat(), mode=self.mode, strategy=op["strategy"], underlying=op["underlying"],
                          instruments=op["instruments"], side=op["side"], qty=qty, lots=op["lots"], entry_time=op["entry_time"], entry_price=op["entry_price"],
                          exit_time=now.isoformat(timespec="seconds"), exit_price=round(fill, 4), gross_pnl=round(gross, 2), charges=round(ch, 2),
                          net_pnl=round(net, 2), plan_followed="Y", regime=op["regime"], notes=f"closes:{trade_id}"))
        return Result("FILLED", "closed", trade_id + "-X")

    def reconcile(self) -> list[Check]:
        rows, out, seen = self.rows(), [], set()
        dup = [r["trade_id"] for r in rows if r["trade_id"] in seen or seen.add(r["trade_id"])]
        out.append(Check("journal_unique_ids", Tri.NO if dup else Tri.YES, f"duplicates {dup[:3]}" if dup else f"{len(rows)} rows, unique", case="D-016"))
        bad = [r["trade_id"] for r in rows if r["net_pnl"] and abs(float(r["gross_pnl"]) - float(r["charges"]) - float(r["net_pnl"])) > 0.011]
        out.append(Check("journal_arithmetic", Tri.NO if bad else Tri.YES, f"net != gross-charges on {bad[:3]}" if bad else "net = gross - charges on every closed row", case="D-016"))
        ids = {r["trade_id"] for r in rows}
        orphan = [r["trade_id"] for r in rows if r["trade_id"].endswith("-X") and r["trade_id"][:-2] not in ids]
        out.append(Check("journal_closes_reference_opens", Tri.NO if orphan else Tri.YES, f"orphan closes {orphan[:3]}" if orphan else "every close references an open row", case="D-016"))
        return out
