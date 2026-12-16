"""Hard risk rules from PROMPT.md §6. Values may be tightened, never loosened."""
from __future__ import annotations

MAX_RISK_PER_TRADE = 0.01
MAX_DAILY_LOSS = 0.02
MAX_WEEKLY_LOSS = 0.04
MAX_DRAWDOWN = 0.08
MAX_OPEN_POSITIONS = 3


def max_lots(capital: float, max_loss_per_lot: float) -> int:
    """Lots allowed so that defined max loss <= 1% of capital. 0 if even one lot is too big."""
    if capital <= 0 or max_loss_per_lot <= 0:
        raise ValueError("capital and max_loss_per_lot must be positive")
    return int((capital * MAX_RISK_PER_TRADE) // max_loss_per_lot)


def halt_reason(capital: float, day_pnl: float, week_pnl: float, peak_equity: float,
                equity: float, open_positions: int, losses_in_row_today: int) -> str | None:
    """Return the first halt condition hit, or None if new entries are allowed."""
    if day_pnl <= -MAX_DAILY_LOSS * capital: return "DAILY_LOSS"
    if week_pnl <= -MAX_WEEKLY_LOSS * capital: return "WEEKLY_LOSS"
    if peak_equity > 0 and (peak_equity - equity) >= MAX_DRAWDOWN * peak_equity: return "MAX_DRAWDOWN"
    if losses_in_row_today >= 2: return "TWO_LOSSES_IN_ROW"
    if open_positions >= MAX_OPEN_POSITIONS: return "MAX_POSITIONS"
    return None
