# M126_10: frozen rules for the paper trial
Locked on 2026-12-23 (IST). NOT STARTED: the trial begins only with the human's go-ahead. Paper only: no broker, no orders, no money.
These rules are not changed once the trial has started. A change means a new strategy, a new name and a new trial from zero.
`strategies/M126_10_RULES.lock` holds the fingerprint of this file and of the two code files that carry the rules; the paper job refuses to run if any of them differs.

## What it is
1. Account: Rs 50,000 on paper. At most 3 stocks ("sleeves"), at most Rs 5,000 in each, so at most Rs 15,000 invested. Whole shares only. The rest stays in cash and earns nothing.
2. Stocks allowed on a decision day: the 100 NSE shares with the highest median daily traded value over the last 60 sessions; EQ series; price Rs 20 to Rs 8,000; at least 252 sessions of history; no funds or ETFs.
3. Ranking: return from the close 126 sessions ago to the close 5 sessions ago, adjusted for splits and bonuses. Only stocks with a positive return.
4. Decision days: sleeve 1 on the first decision day, sleeve 2 seven sessions later, sleeve 3 fourteen sessions later; then each sleeve every 21 sessions. All decisions are made after the close.
5. On its decision day a sleeve keeps its stock if it is still in the top 20. If not, or if it is empty, it sells at the next open and buys the highest of the top 6 that can be bought and is not already held by another sleeve. If none can be bought at that open, or the old stock cannot be sold at that open, it waits for its next decision day.
6. Buying: at the next session's open plus 0.10%. Quantity = the smaller of Rs 8,333 / price and Rs 500 / (10% of price), rounded down (the second one decides: about Rs 5,000).
7. Stop: 10% below the purchase price, fixed, never moved. If the day opens at or below it, the sale is at that open; if it is touched during the day, at the stop price. Both less 0.10%. After a stop the sleeve stays empty until its next decision day.
8. Rights issues, demergers and similar: sold at the close before the ex-date. A stock that does not trade for 5 sessions is closed at its last price.
9. Circuits: no sale on a day the stock closes at its lower circuit or trades at one falling price only; the sale waits for the next open that trades. No purchase on a day it is locked at its upper circuit.
10. Costs on every trade: Angel One delivery charges, taxes and depository fee as coded in `run_s14.cost`.
11. No market filter (a Nifty 200-day filter was tested as S17 and failed), no indicators, no news, no judgement.

## Kill rule (set before the start, by the human)
The question is "is it broken?", not "does it hurt?".
- The account is valued every evening at closing prices. The first evening it is 25% or more below its highest value (starting at Rs 50,000), the trial ends: no new entries, everything is sold at the next open that trades, and the strategy is marked REJECTED. No exceptions, no restart under this name.
- Why 25%: the deepest drop in 63 backtest runs (2011-2026, strict circuits) was 22.5%.
- A file `state/KILL_SWITCH` ends the trial in the same way.
- The 8% drawdown limit stays the limit for REAL money. In the trial, passing it is reported, not acted on. The same goes for the daily and weekly loss limits: they are reported only, because acting on them would test a different strategy.

## What the trial can and cannot say
- No real money is considered before 6 months (126 sessions) of paper trading AND the project's own gate of 30 closed paper trades (PROMPT.md section 7). At about 14 trades a year, 30 trades take about two years.
- In the backtest 38% of all 6-month periods lost money, and the middle result was about +Rs 1,100. A good or bad half year alone proves little.
- The paper job also checks that the past never changes: a row once written is never edited; if fresh data gives a different past, the job stops and says so.

## Where this comes from (honest record)
The version chosen in advance used a 6% stop and FAILED on unseen data. This 10% version was picked after looking at results. There is no clean proof that it works. That is the reason for this trial.
