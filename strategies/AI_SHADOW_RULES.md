# AI shadow log: rules, written before the first signal
Written 2026-12-23 (IST), before the first M126_10 decision. The human's wording: "run it in shadow, every paper signal, log the AI's go and its confidence. After a few months, we'll see if it actually filters losers. Data decides, not belief."

## What it is
1. It never touches a trade. The M126_10 trial runs exactly as locked. `ai_shadow.py` only reads the trial's decisions and keeps its own files in `state/ai_shadow/`.
2. Signal = every BUY or SWITCH line in `state/paper_m126/decisions.csv`. The rules name up to six candidates in order and buy the first that can be bought. The AI rates every one of them, so the bought one always has a rating.
3. For each name the AI writes: go or no-go; confidence 1 to 99 = its chance, in percent, that the trade below ends in profit after costs; one short reason.
4. What it may look at, the same list every time: the facts printed by `ai_shadow todo` (momentum, last five sessions, swings, distance from the high, value traded, board meetings and corporate actions already announced) and public news up to that evening: results due, fraud, regulator or court trouble, promoter pledges or sales, big order or guidance news.
5. Deadline: written, committed and pushed before 09:15 on the next session. The program refuses a rating after that; the signal is then listed as missed and never filled in later. A rating is written once and never changed.

## Red-flag search list (added 2026-12-30 IST, before the first rating; 0 names rated until then)
Taken from the user's `m_daily` report. For every name, search for each of these: statutory auditor resigning; qualified or adverse audit opinion, accounts withdrawn or restated; forensic audit, debarment, suspension or insolvency; results overdue; promoter pledge at 50% or more, or up 10 points; sudden exit of the CEO, CFO or managing director; repeated share issues.
The reason names what was found, or says "none found in public news". Never "clean" or "clear": not finding something is not proof it is not there.

## How a rating is scored
Paper trade with the trial's own numbers: buy at the next open plus 0.10%, whole shares, at most Rs 5,000; stop 10% below; otherwise sold at the open after 21 sessions, less 0.10%; Angel One delivery charges; dividends included; a rights issue or demerger is sold the evening before. A name that cannot be bought at that open is not scored. (In the trial itself a stock can be held longer than 21 sessions; the fixed length makes names comparable.)

## The verdict, once
On the first evening with at least 60 scored names from at least 12 signals. The AI "filters losers" only if ALL are true:
- a. both groups have at least 15 names;
- b. the average result of the go names minus that of the no-go names is above zero, with t at least 2 when each signal counts as one observation (names of the same evening move together);
- c. the no-go names lost money on average (otherwise it threw away winners);
- d. its confidence beats always guessing the overall win rate (Brier score).
Anything else: the AI is not used as a filter. There is no second version on the same data.
Passing does not switch anything on. It would be a new strategy with a new name, a new rule sheet and a new paper trial, decided by the human.
Before the verdict the running score is not used for anything.

## Honest limits
- The trial makes about 14 buys a year, so the bought trades alone cannot answer this in a few months. Rating all six candidates gives up to 84 names a year; the verdict is likely after 9 to 12 months, not sooner.
- The AI behind the ratings may be updated during the trial. The score then judges the process, not one fixed model.
- The AI also knows the project's history. That cannot be hidden, but future prices are unknown to it, which is what counts.
