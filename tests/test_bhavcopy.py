import datetime as dt, pathlib
from src.data import bhavcopy as b

FIX = pathlib.Path(__file__).parent / "fixtures" / "fo_20261215_sample.zip"


def test_url():
    assert b.url_for(dt.date(2026, 12, 15)).endswith("BhavCopy_NSE_FO_0_0_0_20261215_F_0000.csv.zip")


def test_parse_real_sample():
    rows = b.parse(FIX.read_bytes())
    assert len(rows) == 3
    fut = rows[0]
    assert fut["FinInstrmTp"] == "STF" and fut["StrkPric"] is None and fut["ClsPric"] == 416.25
    nifty = b.index_options(rows, "NIFTY")
    assert len(nifty) == 1 and nifty[0]["NewBrdLotQty"] == 65.0
