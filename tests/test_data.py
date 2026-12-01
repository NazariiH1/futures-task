import numpy as np
import pandas as pd
import pytest

from rollkit.data import parse_ticker, generic_panel, contract_panel


def test_parse_ticker_formats():
    assert parse_ticker("TYZ20", "TY").code == "TYZ20"
    assert parse_ticker("TYZ5", "TY").code == "TYZ25"  # one-digit year
    assert parse_ticker("G H20", "G").month == 3       # space inside the ticker
    with pytest.raises(ValueError):
        parse_ticker("TYZ20", "RX")


def _raw(rows):
    cols = ["DATE", "ID", "ROOT", "GEN_RANK", "PX_LAST", "PX_HIGH", "PX_LOW",
            "PX_VOLUME", "OPEN_INT", "FUT_AGGTE_OPEN_INT", "FUT_CUR_GEN_TICKER"]
    df = pd.DataFrame(rows, columns=cols)
    df["DATE"] = pd.to_datetime(df["DATE"])
    return df


def test_generic_panel_cleaning():
    # Fri 2024-03-15, weekend (ffilled), Mon-Tue; generic switch on Tue with stale gen2 values
    days = ["2024-03-14", "2024-03-15", "2024-03-16", "2024-03-17", "2024-03-18", "2024-03-19"]
    g1 = [("TYH24", 110.0, 500, 1000), ("TYH24", 110.5, 400, 900), ("TYH24", 110.5, 400, 900),
          ("TYH24", 110.5, 400, 900), ("TYH24", 110.7, 300, 800), ("TYM24", 110.2, 900, 1900)]
    g2 = [("TYM24", 109.0, 600, 1100), ("TYM24", 109.5, 700, 1200), ("TYM24", 109.5, 700, 1200),
          ("TYM24", 109.5, 700, 1200), ("TYM24", 109.7, 800, 1300), ("TYU24", 109.1, 800, 1300)]
    rows = []
    for d, a, b in zip(days, g1, g2):
        for k, (t, p, v, oi) in ((1, a), (2, b)):
            rows.append([d, f"TY{k} Comdty", "TY", k, p, p, p, v, oi, a[3] + b[3], t])
    wide, rep = generic_panel(_raw(rows), "TY")
    assert list(wide.index.strftime("%Y-%m-%d")) == ["2024-03-14", "2024-03-15", "2024-03-18", "2024-03-19"]
    assert rep["dropped_non_trading"] == 2
    # new gen2 contract TYU24 carried TYM24's volume and OI -> removed as stale
    assert np.isnan(wide.loc["2024-03-19", ("PX_VOLUME", 2)])
    assert np.isnan(wide.loc["2024-03-19", ("OPEN_INT", 2)])
    cp = contract_panel(wide)
    assert cp["OPEN_INT"].loc["2024-03-19", "TYM24"] == 1900  # contract keeps its identity
