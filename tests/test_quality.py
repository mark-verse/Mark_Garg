"""Data-quality checks on tiny SYNTHETIC stores (test inputs, not market data). Structures mirror real incidents D-004/D-005."""
import csv, datetime as dt, os
from src.core.tri import Tri
from src.data import quality as q

H = ["TradDt", "FinInstrmTp", "TckrSymb", "XpryDt", "NewBrdLotQty", "UndrlygPric"]


def put(root, name, rows, header=H):
    os.makedirs(os.path.dirname(os.path.join(root, name)), exist_ok=True)
    with open(os.path.join(root, name), "w", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


def test_incident_d004_old_contract_lot_beside_new_lot_is_not_a_violation(tmp_path):
    # real shape: expiry 2025-01-30 carried lot 25 while later expiries carried 75, same day, same underlying
    for d in ("20250124", "20250127"):
        put(tmp_path, f"data/raw/fo_idx/{d}.csv", [[d, "IDO", "NIFTY", "2025-01-30", 25, 23000], [d, "IDO", "NIFTY", "2025-02-06", 75, 23000]])
    assert q.lot_invariants(str(tmp_path)).state is Tri.YES


def test_same_contract_two_lots_same_day_is_violation(tmp_path):
    put(tmp_path, "data/raw/fo_idx/20250124.csv", [["20250124", "IDO", "NIFTY", "2025-02-06", 25, 1], ["20250124", "IDO", "NIFTY", "2025-02-06", 75, 1]])
    assert q.lot_invariants(str(tmp_path)).state is Tri.NO


def test_lot_change_inside_live_window_is_violation(tmp_path):
    put(tmp_path, "data/raw/fo_idx/20250101.csv", [["20250101", "IDO", "NIFTY", "2025-01-30", 25, 1]])
    put(tmp_path, "data/raw/fo_idx/20250115.csv", [["20250115", "IDO", "NIFTY", "2025-01-30", 75, 1]])
    assert q.lot_invariants(str(tmp_path)).state is Tri.NO


def test_lot_check_with_no_data_is_unknown_not_yes(tmp_path):
    assert q.lot_invariants(str(tmp_path)).state is Tri.UNKNOWN


def cal_rows(**kw): return {k: dict(date=k, state=v) for k, v in kw.items()}


def test_coverage_missing_trading_day_is_no(tmp_path):
    rows = cal_rows(**{"2026-01-05": "TRADING", "2026-01-06": "TRADING"})
    put(tmp_path, "data/raw/fo_idx/20260105.csv", [])
    assert q.coverage("fo_idx", rows, dt.date(2026, 1, 8), str(tmp_path)).state is Tri.NO


def test_coverage_old_unknown_day_is_unknown_not_yes(tmp_path):
    rows = cal_rows(**{"2026-01-05": "UNKNOWN"})
    assert q.coverage("fo_idx", rows, dt.date(2026, 1, 8), str(tmp_path)).state is Tri.UNKNOWN


def test_coverage_closed_days_need_no_file_and_complete_is_yes(tmp_path):
    rows = cal_rows(**{"2026-01-05": "TRADING", "2026-01-06": "CLOSED"}); put(tmp_path, "data/raw/fo_idx/20260105.csv", [])
    assert q.coverage("fo_idx", rows, dt.date(2026, 1, 8), str(tmp_path)).state is Tri.YES


def test_freshness_counts_trading_days_not_calendar_days(tmp_path):
    rows = cal_rows(**{"2026-01-02": "TRADING", "2026-01-03": "CLOSED", "2026-01-04": "CLOSED", "2026-01-05": "TRADING", "2026-01-06": "TRADING"})
    put(tmp_path, "data/raw/fo_idx/20260102.csv", [])
    assert q.freshness(rows, dt.date(2026, 1, 6), str(tmp_path)).state is Tri.NO          # 2 trading days behind
    put(tmp_path, "data/raw/fo_idx/20260105.csv", [])
    assert q.freshness(rows, dt.date(2026, 1, 6), str(tmp_path)).state is Tri.YES         # 1 behind: allowed lag


def test_price_crosscheck_disagreement_is_no_and_agreement_yes(tmp_path):
    put(tmp_path, "data/raw/fo_idx/20260105.csv", [["20260105", "IDO", "NIFTY", "2026-01-13", 65, 25000.0]])
    ih = ["Index Name", "Closing Index Value"]
    put(tmp_path, "data/raw/ind/20260105.csv", [["Nifty 50", 25000.0]], ih)
    assert q.price_crosscheck(str(tmp_path)).state is Tri.YES
    put(tmp_path, "data/raw/ind/20260105.csv", [["Nifty 50", 25100.0]], ih)
    assert q.price_crosscheck(str(tmp_path)).state is Tri.NO


def test_price_crosscheck_without_overlap_is_unknown(tmp_path):
    assert q.price_crosscheck(str(tmp_path)).state is Tri.UNKNOWN
