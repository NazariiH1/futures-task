"""Continuous price.

Each daily change is measured within one contract: the contract held at the close of t-1
earns its own move from t-1 to t; the switch F -> N happens at the close of P.

Additive (Panama) back-adjustment, anchored at the latest price:
    A_t = A_T - sum_{u>t} d_u,  d_u = held-contract point change
Preserves daily point changes (P&L per contract). Distorts levels (shifted by the sum of
later roll gaps) and therefore % returns.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def build_continuous_price(wide: pd.DataFrame, cp: dict, held: pd.Series) -> pd.DataFrame:
    px = cp["PX_LAST"]
    days = px.index
    prev = held.shift(1)
    d = pd.Series(np.nan, index=days)
    r = pd.Series(np.nan, index=days)
    for i in range(1, len(days)):
        c = prev.iloc[i]
        p0, p1 = px.at[days[i - 1], c], px.at[days[i], c]
        d.iloc[i], r.iloc[i] = p1 - p0, p1 / p0 - 1
    held_px = pd.Series([px.at[t, c] for t, c in held.items()], index=days)
    panama = held_px.iloc[-1] - d.fillna(0)[::-1].cumsum()[::-1].shift(-1).fillna(0)
    return pd.DataFrame({"held": held, "raw_gen1": wide[("PX_LAST", 1)], "held_px": held_px,
                         "panama": panama, "true_d": d, "true_ret": r})


def distortion_report(px: pd.DataFrame) -> pd.DataFrame:
    """What each series gets wrong vs the true held-contract P&L."""
    rows = []
    for name in ["raw_gen1", "panama"]:
        s = px[name]
        rows.append(dict(
            series=name,
            max_point_change_error=(s.diff() - px["true_d"]).abs().max(),
            max_return_error_bp=1e4 * (s.pct_change() - px["true_ret"]).abs().max(),
            max_level_error_pct=100 * ((s - px["held_px"]).abs() / px["held_px"]).max(),
        ))
    return pd.DataFrame(rows).set_index("series")
