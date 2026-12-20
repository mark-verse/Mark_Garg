"""EOD backtester for a defined-risk NIFTY bull-put credit spread, expiry to expiry.

Baseline rules (V0):
- Entry: at the CLOSE of the first trading day after an expiry, on the next weekly expiry.
- Short put: highest strike <= underlying * (1 - otm_pct). Long put: short - width.
- Fill: close price -/+ slippage_pct of premium (sell lower, buy higher). EOD data has no bid/ask.
- Exit: hold to expiry; settle at intrinsic vs the expiry-day underlying close (proxy for
  the official settlement price).
- Costs: src.backtest.costs on both legs at entry; STT on exercised ITM intrinsic at expiry.

Optional rules added after RCA-20261218-01 (all default OFF so V0 is reproducible; mtm_stop_mult added for S7):
- min_edge_ratio (theta): enter only if credit_after_slippage >= theta * fair value of the
  spread under trailing realised vol (Black-76, zero drift). Uses closes up to the PRIOR day
  only. If vol history is insufficient the trade is skipped (never guessed).
- spot_stop: exit at the close of any day where the underlying closes <= short strike, buying
  back the spread at that day's close marks (+/- slippage). Required by PROMPT.md §6 (every
  position needs an exit rule).
Signals use only data dated before the entry day (vol) / on the decision day (marks).
"""
from __future__ import annotations
from collections import defaultdict
from datetime import date
from src.backtest.costs import charges
from src.backtest.fairvalue import put_spread_fair, realised_vol


def _chain(rows, day, expiry):
    return {r["StrkPric"]: r for r in rows if r["TradDt"] == day and r["XpryDt"] == expiry
            and r["OptnTp"] == "PE" and r["FinInstrmTp"] == "IDO" and (r["ClsPric"] or 0) > 0}


def run(rows_by_day: dict[str, list[dict]], otm_pct: float, width: float, slippage_pct: float,
        rates: dict, min_oi: float = 0.0, *, min_edge_ratio: float | None = None,
        vol_lookback: int = 20, spot_stop: bool = False,
        entry_start: str | None = None, entry_end: str | None = None,
        entry_gate: dict[str, bool] | None = None, mtm_stop_mult: float | None = None):
    days = sorted(rows_by_day)
    spot_by_day = {d: rows_by_day[d][0]["UndrlygPric"] for d in days if rows_by_day[d]}
    trades, skipped = [], defaultdict(int)
    # An expiry is real only if that contract traded ON its expiry date. Far-dated contracts listed
    # under an older expiry calendar were later re-dated by NSE and leave phantom dates (e.g. 2026-03-26)
    # in the rows; counting them made results depend on how much history was loaded (RCA-04).
    expiries = sorted({r["XpryDt"] for d in days for r in rows_by_day[d]
                       if r["FinInstrmTp"] == "IDO" and r["XpryDt"] == r["TradDt"]})
    for i, day in enumerate(days):
        if i == 0 or days[i - 1] not in expiries:
            continue  # enter only the day after an expiry
        if (entry_start and day < entry_start) or (entry_end and day > entry_end):
            continue
        if entry_gate is not None and not entry_gate.get(day, False):
            skipped["gate_closed_or_unknown"] += 1; continue  # unknown gate => no trade, never guessed
        rows = rows_by_day[day]
        nxt = [e for e in expiries if e > day]
        if not nxt:
            break
        exp = nxt[0]
        if exp not in rows_by_day:
            skipped["no_expiry_data"] += 1; continue
        ch = _chain(rows, day, exp)
        if not ch:
            skipped["empty_chain"] += 1; continue
        spot = next(iter(ch.values()))["UndrlygPric"]
        lot = int(next(iter(ch.values()))["NewBrdLotQty"])
        cands = [k for k in ch if k <= spot * (1 - otm_pct)]
        if not cands:
            skipped["no_strike"] += 1; continue
        ks = max(cands); kl = ks - width
        if kl not in ch or ch[ks]["OpnIntrst"] < min_oi or ch[kl]["OpnIntrst"] < min_oi:
            skipped["illiquid_or_missing_wing"] += 1; continue
        s_px = ch[ks]["ClsPric"] * (1 - slippage_pct); l_px = ch[kl]["ClsPric"] * (1 + slippage_pct)
        credit = s_px - l_px
        if credit <= 0:
            skipped["no_credit"] += 1; continue
        fair = edge = None
        if min_edge_ratio is not None:
            hist = [spot_by_day[d] for d in days[:i]]  # closes strictly before entry day
            sig = realised_vol(hist, vol_lookback)
            if sig is None:
                skipped["insufficient_vol_history"] += 1; continue
            T = (date.fromisoformat(exp) - date.fromisoformat(day)).days / 365.0
            fair = put_spread_fair(spot, ks, kl, sig, T)
            edge = credit / fair if fair > 0 else float("inf")
            if edge < min_edge_ratio:
                skipped["edge_below_theta"] += 1; continue
        entry_cost = (charges("sell", "option", s_px, lot, rates)["total"]
                      + charges("buy", "option", l_px, lot, rates)["total"])
        exit_day, reason = exp, "expiry"
        if spot_stop:
            for d2 in days[i + 1:]:
                if d2 >= exp:
                    break
                if spot_by_day[d2] <= ks:
                    c2 = _chain(rows_by_day[d2], d2, exp)
                    if ks in c2 and kl in c2:
                        exit_day, reason = d2, "spot_stop"
                        buy_s = c2[ks]["ClsPric"] * (1 + slippage_pct)
                        sell_l = c2[kl]["ClsPric"] * (1 - slippage_pct)
                        break
                    skipped["stop_marks_missing"] += 1
        if mtm_stop_mult is not None and reason == "expiry":
            # S7 (D-023): exit at the first daily close where the spread's buy-back cost >= mult * credit.
            # Both legs must have a close that day; missing marks are COUNTED and the stop is not evaluated (never guessed).
            for d2 in days[i + 1:]:
                if d2 >= exp:
                    break
                c2 = _chain(rows_by_day[d2], d2, exp)
                if ks not in c2 or kl not in c2:
                    skipped["mtm_marks_missing"] += 1; continue
                b_s = c2[ks]["ClsPric"] * (1 + slippage_pct); s_l = c2[kl]["ClsPric"] * (1 - slippage_pct)
                if b_s - s_l >= mtm_stop_mult * credit:
                    exit_day, reason, buy_s, sell_l = d2, "mtm_stop", b_s, s_l
                    break
        if reason in ("spot_stop", "mtm_stop"):
            gross = (credit - (buy_s - sell_l)) * lot
            cost = entry_cost + charges("buy", "option", buy_s, lot, rates)["total"] \
                + charges("sell", "option", sell_l, lot, rates)["total"]
            settle = spot_by_day[exit_day]
        else:
            exp_rows = [r for r in rows_by_day[exp] if r["FinInstrmTp"] == "IDO" and r["XpryDt"] == exp]
            settle = exp_rows[0]["UndrlygPric"]
            iv_s = max(ks - settle, 0.0); iv_l = max(kl - settle, 0.0)
            gross = (credit - (iv_s - iv_l)) * lot
            cost = entry_cost + iv_l * lot * rates["stt_options_sell_pct"] / 100  # STT on exercised long leg
        max_loss = (width - credit) * lot
        net = gross - cost
        trades.append(dict(entry=day, expiry=exp, exit=exit_day, reason=reason, spot=spot, short=ks,
                           long=kl, lot=lot, credit=credit, fair=fair, edge=edge, settle=settle,
                           gross=gross, charges=cost, net=net, max_loss=max_loss,
                           R=net / max_loss if max_loss > 0 else None))
    return trades, dict(skipped)
