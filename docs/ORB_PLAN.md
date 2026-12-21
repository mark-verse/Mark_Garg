# Opening Range Breakout (ORB): build checklist (S8, NOT STARTED)
Status: plan only. No code, no backtest, no result. Research is paused (PROGRESS.md) until the human supplies the data source in step 1.
Source: the human's spoken description (voice call, 2026-12-21; transcript unverified). Every number below is either from that description and marked GUESS, or from PROMPT.md and marked SPEC. Nothing here is evidence yet (D-009 ledger rule).

## Rule as described
| # | Rule | Value | Status |
|---|---|---|---|
| 1 | Do not trade 09:15–09:30; the range is that window's high and low | 15 min | GUESS (PROMPT §6 already forbids entries 09:15–09:20) |
| 2 | Long when a candle CLOSES above the range high; short when it closes below the low | candle size not stated | GUESS: pick one size (e.g. 5 min) in the pre-registration |
| 3 | Stop = opposite side of the range | – | GUESS |
| 4 | Exit if the stop is not hit | 15:15 IST, never overnight | SPEC (PROMPT §6: intraday flat by 15:15) |
| 5 | One trade per day: the first breakout only | 1 | GUESS |
| 6 | Skip the day if range is wider than | ~1% of price | GUESS: the human said the backtest should tune it, on the training part only |
| 7 | Position size = risk amount ÷ stop distance, capped so exposure ≤ capital | 1% risk | SPEC for 1% (PROMPT §6); the cap is the human's own addition |
| 8 | No new entries after 14:45 | – | SPEC (PROMPT §6): a breakout first appearing after 14:45 is skipped and counted |

## Order of work (the human agreed this order)
1. **Data first.** Find a source of intraday (minute) bars for the instrument; record how far back it goes and check for gaps (missing minutes, missing days, split/bonus adjustments). Result is YES / NO / UNKNOWN per check (D-005); a day with gaps is excluded AND counted, never filled. We have NO intraday data today (D-012, docs/EXCLUSIONS.md); EOD bhavcopy cannot test this. **Blocked on the human's data decision.**
2. **Cost config.** Every rate in `config/costs.yaml` stays UNVERIFIED until checked against the broker's current charge sheet. The 2026-12-21 call's walk-through (≈ ₹70–75 round trip on a ₹50,000 equity trade, roughly 15% of a ₹500 risk) came from memory, is not verified, and is NOT used as input. Run results with and without costs side by side.
3. **Range and breakout rule**, with tests on a few hand-checked days (inputs written by hand, labelled as test inputs, not market data).
4. **Stop, 15:15 exit, one trade a day, position-size rule and the exposure cap**, each with a test. Gap-through-stop and a stop touched in the same candle as entry need an explicit pre-registered convention (assume the stop is hit first = the safe side, D-016).
5. **Split**: pre-register train/test (calendar split; last part held out), tune only the range-width cutoff on train, judge ONCE on test. Log every variant in `backtests/TRIALS.md`.

## Report (every figure after costs, with the no-cost figure beside it)
Trade count (judge nothing under about 300 trades), win rate, average win and average loss in R, profit factor (bar 1.3 = GUESS; PROMPT §7 gates also apply), expectancy per trade, max drawdown, worst losing streak, total costs paid, number of days skipped by each rule (wide range, no breakout, after 14:45, missing data) so no skip is silent.

## Open decisions (NEEDS HUMAN DECISION)
- **Instrument**: the description uses cash-equity shares; PROMPT.md covers NIFTY/BANKNIFTY F&O (futures or option buying). Which one?
- **Capital**: ₹50,000 was said on the call (voice record, unverified); `config/settings.yaml` still has capital null. Confirm in writing before it is used. At ₹50,000 the 1% risk is ₹500, below one NIFTY futures lot's typical risk, so index futures may be infeasible at that size.
- **Intraday data source and its cost.**
- **Candle size** for the breakout close.
Verified-claim note: the voice assistant said "the earlier research kept running into" the lack of minute data. That is accurate for this repo (S1–S7 were end-of-day; see D-012, TRIALS.md, PROGRESS.md iteration 9), not something new.
