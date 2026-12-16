"""Backtest metrics from a list of per-trade net PnL (INR). Pure functions."""
from __future__ import annotations
import math


def max_drawdown(equity: list[float]) -> float:
    peak, mdd = -math.inf, 0.0
    for e in equity:
        peak = max(peak, e); mdd = max(mdd, peak - e)
    return mdd


def summary(pnls: list[float], capital: float) -> dict:
    if not pnls:
        return {"trades": 0, "note": "INSUFFICIENT DATA"}
    wins = [p for p in pnls if p > 0]; losses = [p for p in pnls if p <= 0]
    eq, s = [], capital
    for p in pnls:
        s += p; eq.append(s)
    gl = -sum(losses)
    top5 = sum(sorted(pnls, reverse=True)[:5])
    return {
        "trades": len(pnls),
        "net_pnl": sum(pnls),
        "expectancy": sum(pnls) / len(pnls),
        "win_rate": len(wins) / len(pnls),
        "avg_win": sum(wins) / len(wins) if wins else 0.0,
        "avg_loss": sum(losses) / len(losses) if losses else 0.0,
        "profit_factor": (sum(wins) / gl) if gl > 0 else math.inf,
        "max_dd_inr": max_drawdown([capital] + eq),
        "max_dd_pct": max_drawdown([capital] + eq) / capital * 100,
        "top5_share": top5 / sum(pnls) if sum(pnls) > 0 else None,
    }
