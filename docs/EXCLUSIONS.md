# What this system does NOT cover (so a gap is never mistaken for a negative result)
`runner.EXCLUDED_ALWAYS` prints the live subset of this list in every daily report (field `excluded`).

| Excluded | Why | Consequence | Would change if |
|---|---|---|---|
| BSE / SENSEX (weekly expiry per PROMPT §3) | every dataset is NSE | no SENSEX research, no BSE holiday check | a BSE source is added |
| Intraday bars, bid/ask, implied volatility | EOD bhavcopy only; connectors checked 2026-12-19 do not provide Indian intraday/IV (D-012) | intraday strategies = INSUFFICIENT DATA; liquidity filter UNKNOWN (D-015) | a broker API or paid vendor is connected |
| F&O ban list, event calendar (RBI/Budget/FOMC/elections) | no source | gate inputs UNKNOWN, entries blocked (D-019) | sources are connected |
| Unrealised PnL | no mark source | shown UNKNOWN, never 0 | marks are available |
| Index options other than NIFTY/BANKNIFTY in `fo_idx` | storage choice (fo_idx is 258 MB for two indices) | FINNIFTY/MIDCPNIFTY/NIFTYNXT50 are only in `fo_fut` (futures) and `fo_all` (options, ±35% strike, ≤60d) | needed by a strategy |
| `fo_all` options beyond 60 days to expiry or >35% from spot | storage choice | LEAPS-style and deep-OTM contracts invisible | needed by a strategy |
| S3 universe: top-60 liquid futures; legs with a >12% one-day move dropped (corporate-action guard) | research design (backtests/TRIALS.md S3) | small/illiquid names and 2–7 legs per signal were excluded; counts printed per signal in TRIALS.md | a corporate-action feed exists |
| Third independent source for the trading calendar | NSE holiday list not reachable | CLOSED days rest on two NSE files (partial independence) | an independent calendar is available |
| Calendar days after today | not knowable | UNKNOWN until old enough to be published | time passes |
| Strategy performance claims | none validated | S1 REJECTED, S2 REJECTED, S3/S4 NOT_VALIDATED, S5 REJECTED (strategies/registry.yaml) | a strategy passes PROMPT §7 gates |
