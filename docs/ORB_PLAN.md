# Opening Range Breakout (ORB): build checklist (S8, NOT STARTED)
Status: plan only (instrument chosen: cash equities, no options). No code, no backtest, no result. Research is paused (PROGRESS.md) until the human supplies the data source in step 1.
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

## Step 1 findings so far: minute-bar sources checked 2026-12-21 (real calls, none usable)
| source | result |
|---|---|
| NSE archives (bhavcopy, index files) | end-of-day only; no intraday history exists there |
| FMP connector | chart tool exposes only end-of-day endpoints here; earlier price/quote/index calls for NSE were refused as "requires a higher plan" |
| Alpha Vantage connector | SYMBOL_SEARCH for Reliance NSE returned no matches; TIME_SERIES_INTRADAY for RELIANCE.BSE returned "premium endpoint". UNKNOWN whether a paid key would cover NSE/BSE minute bars; not verified |
| Composio: Wealthnow | minute bars for US-listed tickers only; needs a Pro plan and a connection |
| Composio: Finnhub candles | premium; not in the instant-account list; Indian exchange coverage not verified |
| TextToQuant | crypto only on this plan |
Not checked (needs the human's account or a network/credential change): broker historical-data APIs (e.g. Zerodha Kite Connect, Upstox, Angel One SmartAPI, Dhan) and paid vendors. From memory only, unverified: several offer minute candles for NSE equities with limited history per request; confirm depth, adjustment for splits/bonus, price and terms on their sites before relying on any of them.

## Angel One SmartAPI check (2026-12-21; web research only, NO API call made)
Sources: smartapi.angelone.in FAQ and forum release notes, plus third-party summaries (indfolio.com, algodevelop.com). Treat third-party figures as UNVERIFIED until the official docs/quotas are confirmed on the account.
| question | finding | status |
|---|---|---|
| Cost | SmartAPI incl. historical data is free; normal brokerage/taxes on trades still apply | official FAQ (YES) |
| NSE equity intraday depth | from 2016-01-01 per an Angel One moderator (2024-03 forum post); one user reports 15-min data only from 2016-10-03, so the real start must be checked per symbol | OFFICIAL but UNVERIFIED in practice |
| Minute request size | ONE_MINUTE: 30 days per request (max 8,000 records); FIVE_MINUTE 100 days | official release note; 30-day cap means ~120 requests per stock per decade |
| Rate limits | historical candles: official table says 3/s, 120/min, 5,000/hour; a third-party page says 2/s, 40/min, 2,000/hour. CONFLICT: use the stricter until checked | UNKNOWN |
| Split/bonus adjustment | NOT adjusted for corporate actions (the SmartAPI FAQ, quoted by a third party). A 1:1 bonus looks like a −50% overnight move and would fake stop-outs and breakouts | **We must adjust ourselves or exclude affected days; needs a corporate-actions source. NEEDS DECISION** |
| Access | login needs client code + PIN + TOTP; an app/API key is created on the SmartAPI portal; API order execution needs a registered static IP (from 2026-04-01) but we only read data | official docs via third party |
| Network | the sandbox allowlist does not include Angel One hosts; adding them needs the human's approval (update_environment prompt) | BLOCKED until approved |
Next (only after Abinash fills `.env` and says go): approve network host, make ONE test request for one liquid stock and one day, check timestamps/gaps/volume, then backfill the pre-registered stock list with a gap report (D-005: missing minutes are excluded and counted, never filled).
Credentials: `.env` (gitignored, empty slots for ANGEL_API_KEY, ANGEL_API_SECRET, ANGEL_CLIENT_ID, ANGEL_PIN, ANGEL_TOTP_SECRET). `.env.example` lists the names only.

## Angel One: first real calls (2026-12-21, read-only; client in `src/data/angel.py`)
- Login with the human's own credentials (from the gitignored `.env`) worked. Only the login and the candle-data endpoint are used; no order endpoint exists in the client.
- SBIN-EQ, one-minute bars, 2026-12-18: 375 rows = a full session 09:15–15:29, no gaps for that day.
- History depth probe (SBIN one-minute, 3–4 day windows): data returned for 2016-10-03, 2017, 2018, 2020, 2022, 2024. EMPTY for 2016-01-04 and 2016-06-01. So the real start for NSE equity minute bars is on or after about 2016-10 (the official note said 2016-01-01; observed otherwise). Empty responses are recorded as UNKNOWN/no data, not as zero.
- Cross-check vs NSE bhavcopy underlying price (9 days, Mar 2025, SBIN): last-minute close vs NSE closing price differ by 0.0–1.8 rupees (≈ 0–0.25%), consistent with NSE's close being a late-session VWAP rather than the last print. Not an exact match by design: do not use bhavcopy as the minute-bar close.
- Corporate actions: Reliance minute bars around the 2017-09-07 bonus show ≈ ₹402–406 on every day, no overnight halving, which suggests the history may be back-adjusted for that event, contrary to the third-party claim of "unadjusted". I could not confirm raw prices independently (no pre-2024 bhavcopy held). Status: UNKNOWN. Treat adjustment as unverified; the backtest must (a) flag any single-day move > about 20% for review and (b) be re-checked against a second source before trusting pre-2024 results.
- One-minute cap per call is 30 days; the single test requests above made about 20 calls in total, well inside every limit.

## Decisions made by the human (2026-12-21)
- **Instrument: cash equities first** (or the NIFTY index through a NIFTY ETF; index futures are a later option). **No options** in the first test: wide spreads, expiry effects and different taxes would muddy it. Index futures are also too large for the 1% rule at ₹50,000 (one lot's stop risk exceeds ₹500).
- Consequence to handle: PROMPT.md is written for NIFTY/BANKNIFTY F&O (§2–§6, §9 costs). Cash equity intraday needs its own cost model (brokerage, STT on the sell side, exchange charges, GST, stamp duty on the buy side) as a new section in `config/costs.yaml`, every rate UNVERIFIED until checked against the broker's charge sheet. The ≈ ₹70–75 round-trip figure from the call is from memory and is not an input. The §6 risk rules (1% risk, 2% daily, 3 positions, SL on every position, flat by 15:15) apply unchanged.
- Which stocks: NOT decided. Pick the universe BEFORE looking at any results (for example a fixed liquid list such as NIFTY 50 constituents as of the start date, to avoid survivorship bias) and record it in TRIALS.md.

- **Capital: ₹50,000, confirmed by the human in writing 2026-12-21**, set in `config/settings.yaml`; 1% risk = ₹500 per trade. Both are starting points to tune, not a verified account balance. At this size fixed costs (≈15% of the risk by the call's unverified estimate) weigh heavily, and a ₹10,000 start would change sizing a lot. (No ₹10,000 backtest exists in this repo; earlier research assumed ₹5L (S1) and ₹10L (S2).)

## Still needed from the human (NEEDS HUMAN DECISION)
- **Intraday data source** (minute bars for the chosen stocks/ETF, years of history, adjusted for splits/bonus) and its cost. Step 1 is blocked on this.
- **Candle size** for the breakout close.
- **Broker** and its verified charge sheet.
Verified-claim note: the voice assistant said earlier research kept hitting the end-of-day data wall. That is accurate for this repo (S1–S7 were end-of-day; see D-012, TRIALS.md, PROGRESS.md iteration 9).
