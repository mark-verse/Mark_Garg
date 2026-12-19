# NIFTY-QUANT scaffold (PAPER mode). See PROMPT.md.

## Hardening docs
- docs/DECISIONS.md: why each rule exists (failure next to fix).
- docs/FAILURE_MODES.md: per-part failure/misuse outcome + known-untested list.
- docs/EXCLUSIONS.md: what is not covered.
- Run order: build_calendar -> sync -> runner --refresh -> analytics.pnl. Tests: python3 -m pytest -q.
