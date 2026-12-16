"""EOD backtester for a defined-risk NIFTY bull-put credit spread, expiry to expiry.

Rules (deliberately simple, parameters logged per trial in backtests/TRIALS.md):
- Entry: at the CLOSE of the first trading day after an expiry, on the next weekly expiry.
- Short put: highest strike <= underlying * (1 - otm_pct). Long put: short - width.
- Fill: close price -/+ slippage_pct of premium (sell lower, buy higher). EOD data has no bid/ask.
- Exit: hold to expiry; settle at intrinsic vs the expiry-day underlying close (proxy for
  the official settlement price; recorded as an approximation).
- Costs: src.backtest.costs on both legs at entry; STT on exercised ITM intrinsic at expiry.
Signals use only data dated on or before the entry day (no look-ahead).
"""
from __future__ import annotations
from collections import defaultdict
from src.backtest.costs import charges


def _chain(rows, day, expiry):
    return {r["StrkPric"]: r for r in rows if r["TradDt"] == day and r["XpryDt"] == expiry
            and r["OptnTp"] == "PE" and r["FinInstrmTp"] == "IDO" and (r["ClsPric"] or 0) > 0}


def run(rows_by_day: dict[str, list[dict]], otm_pct: float, width: float, slippage_pct: float,
        rates: dict, min_oi: float = 0.0) -> list[dict]:
    days = sorted(rows_by_day)
    trades, skipped = [], defaultdict(int)
    expiries = sorted({r["XpryDt"] for d in days for r in rows_by_day[d] if r["FinInstrmTp"] == "IDO"})
    for i, day in enumerate(days):
        if i == 0 or days[i - 1] not in expiries:
            continue  # enter only the day after an expiry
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
        exp_rows = [r for r in rows_by_day[exp] if r["FinInstrmTp"] == "IDO" and r["XpryDt"] == exp]
        settle = exp_rows[0]["UndrlygPric"]
        iv_s = max(ks - settle, 0.0); iv_l = max(kl - settle, 0.0)
        gross = (credit - (iv_s - iv_l)) * lot
        cost = charges("sell", "option", s_px, lot, rates)["total"] + charges("buy", "option", l_px, lot, rates)["total"]
        cost += iv_l * lot * rates["stt_options_sell_pct"] / 100  # STT on exercised long leg intrinsic
        max_loss = (width - credit) * lot
        net = gross - cost
        trades.append(dict(entry=day, expiry=exp, spot=spot, short=ks, long=kl, lot=lot,
                           credit=credit, settle=settle, gross=gross, charges=cost, net=net,
                           max_loss=max_loss, R=net / max_loss if max_loss > 0 else None))
    return trades, dict(skipped)
