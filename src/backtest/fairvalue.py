"""Black-76 (zero rate) put and put-spread fair value, and trailing realised vol.
Used to ask: is the market credit larger than what recent realised volatility says the
spread is worth? (an implied-vs-realised premium filter). Pure functions."""
from __future__ import annotations
import math


def _N(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def put_b76(F: float, K: float, sigma: float, T: float) -> float:
    if T <= 0 or sigma <= 0:
        return max(K - F, 0.0)
    v = sigma * math.sqrt(T)
    d1 = (math.log(F / K) + 0.5 * v * v) / v
    d2 = d1 - v
    return K * _N(-d2) - F * _N(-d1)


def put_spread_fair(F: float, k_short: float, k_long: float, sigma: float, T: float) -> float:
    """Value of (short k_short put, long k_long put), k_short > k_long, per unit."""
    return put_b76(F, k_short, sigma, T) - put_b76(F, k_long, sigma, T)


def realised_vol(closes: list[float], lookback: int) -> float | None:
    """Annualised zero-mean close-to-close vol from the last `lookback` log returns.
    None if fewer than lookback returns are available (never guess)."""
    if len(closes) < lookback + 1:
        return None
    c = closes[-(lookback + 1):]
    rs = [math.log(c[i] / c[i - 1]) for i in range(1, len(c))]
    return math.sqrt(sum(r * r for r in rs) / len(rs)) * math.sqrt(252)
