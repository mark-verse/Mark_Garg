"""The ledger must be honest and in sync with the code (D-001..D-021). A drifted constant or an unexplained cutoff fails the build."""
import re, yaml
from src.core import deps, params
from src.data import quality as q
from src.execution import paper
from src.risk import gate, limits


def test_ledger_valid_every_value_has_basis_case_and_guess_has_review_trigger():
    assert params.validate(params.load()) == []


def test_dependency_registry_complete_for_every_external_input():
    assert deps.validate(deps.load()) == []


def test_ledger_values_equal_code_constants():
    p = {k: v["value"] for k, v in params.load().items()}
    assert (p["risk_per_trade"], p["max_daily_loss"], p["max_weekly_loss"], p["max_drawdown"], p["max_open_positions"]) == \
           (limits.MAX_RISK_PER_TRADE, limits.MAX_DAILY_LOSS, limits.MAX_WEEKLY_LOSS, limits.MAX_DRAWDOWN, limits.MAX_OPEN_POSITIONS)
    assert p["max_margin_pct"] == gate.MAX_MARGIN_PCT and p["max_spread_pct_of_premium"] == gate.MAX_SPREAD_PCT_OF_PREMIUM
    assert p["max_orders_per_sec"] == paper.MAX_ORDERS_PER_SEC == yaml.safe_load(open("config/settings.yaml"))["max_orders_per_sec"]
    assert (p["price_tol_bps"], p["lot_window_days"], p["max_stale_trading_days"]) == (q.PRICE_TOL_BPS, q.LOT_WINDOW_DAYS, q.MAX_STALE_TRADING_DAYS)
    from src.data import calendar as cal
    assert p["closure_lag_days"] == cal.LAG_DAYS


def test_risk_limits_were_not_loosened_vs_prompt():
    assert limits.MAX_RISK_PER_TRADE <= 0.01 and limits.MAX_DAILY_LOSS <= 0.02 and limits.MAX_WEEKLY_LOSS <= 0.04 and limits.MAX_DRAWDOWN <= 0.08 and limits.MAX_OPEN_POSITIONS <= 3


def test_guess_params_are_listed_never_hidden():
    g = params.guesses_in_effect(); assert g["count"] == len(g["ids"]) >= 1 and "paper_slippage_pct" in g["ids"]


def test_dependency_timeouts_marked_guess_are_honest():
    txt = open("config/dependencies.yaml").read()
    assert len(re.findall(r"timeout_s: \d+\s+# GUESS", txt)) >= 4          # unmeasured timeouts must say so
