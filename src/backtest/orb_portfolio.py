"""Stage B: apply PROMPT §6 portfolio rules to ORB plans, for ONE trading day at a time. Pure, no I/O.
Rules: <=3 open positions; qty capped by free cash (no leverage); after 2 consecutive CLOSED losses no more entries today;
daily net loss >= 2% of capital halts entries; ties in entry minute go to the smaller range%. Exits are processed before entries in the same minute."""
from __future__ import annotations
from src.backtest import orb

MAX_OPEN, MAX_CONSEC_LOSS, DAILY_LOSS_PCT = 3, 2, 0.02


def run_day(cands: list[tuple], capital: float, risk_inr: float, rates: dict, start_cash: float | None = None, min_order: float = 0.0):
    """cands: [(symbol, Plan)]. Returns (trades, skipped_counts). Cash is intraday-only (everything is flat by 15:14)."""
    cash = capital if start_cash is None else start_cash
    skipped = {"max_open": 0, "qty_lt_1": 0, "halt_consec_losses": 0, "halt_daily_loss": 0}
    order = sorted(cands, key=lambda c: (c[1].entry_idx, c[1].range_pct))
    open_pos, trades, consec, day_net = [], [], 0, 0.0
    def close_due(upto: int):
        nonlocal cash, consec, day_net
        for p in sorted([p for p in open_pos if p["plan"].exit_idx <= upto], key=lambda p: p["plan"].exit_idx):
            open_pos.remove(p); s = p["settle"]
            cash += p["notional"] + s["net"]          # longs and shorts alike: the cash tied up comes back plus net P&L
            day_net += s["net"]; consec = consec + 1 if s["net"] < 0 else 0
    for sym, pl in order:
        close_due(pl.entry_idx)
        if consec >= MAX_CONSEC_LOSS: skipped["halt_consec_losses"] += 1; continue
        if day_net <= -DAILY_LOSS_PCT * capital: skipped["halt_daily_loss"] += 1; continue
        if len(open_pos) >= MAX_OPEN: skipped["max_open"] += 1; continue
        q = orb.size(pl, risk_inr, cash)
        if q < 1: skipped["qty_lt_1"] += 1; continue
        if q * pl.entry_px < min_order: skipped["small_order"] = skipped.get("small_order", 0) + 1; continue
        s = orb.settle(pl, q, rates); notional = pl.entry_px * q
        cash -= notional                                              # shorts also tie up cash (no leverage assumed, conservative)
        pos = dict(symbol=sym, plan=pl, settle=s, notional=notional); open_pos.append(pos)
        trades.append(dict(symbol=sym, notional=notional, side=pl.side, entry_idx=pl.entry_idx, exit_idx=pl.exit_idx, reason=pl.exit_reason, **s))
    close_due(10_000)
    return trades, skipped
