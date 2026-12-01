"""Continuous open interest.

gen1_oi       OI of the 1st generic: collapses every roll as positions migrate (naive).
total_oi      OI(front) + OI(next) by contract: migration F -> N cancels exactly. Still has a
              transient hump during the roll (dealers intermediating calendar spreads hold
              both legs for a while, adding OI to both).
roll_neutral  total_oi with log changes inside roll zones set to zero; the net change over
              the zone is booked on the first day after it. Real-time (no look-ahead): only
              positions genuinely closed rather than rolled show up as a change.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _runs(mask: pd.Series):
    m, out, i = mask.values, [], 0
    while i < len(m):
        if m[i]:
            j = i
            while j + 1 < len(m) and m[j + 1]:
                j += 1
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def build_oi(wide: pd.DataFrame, zone: pd.Series) -> pd.DataFrame:
    agg, o1, o2 = wide[("AGG_OI", 0)], wide[("OPEN_INT", 1)], wide[("OPEN_INT", 2)]
    # a leg removed as stale is imputed from the aggregate (rest of the bond curve is ~0)
    total = (o1.fillna((agg - o2).clip(lower=0)) + o2.fillna((agg - o1).clip(lower=0))).ffill()
    logt = np.log(total)
    d = logt.diff().fillna(0.0)
    accum = pd.Series(1.0, index=total.index)  # days of information in each day's change
    for a, b in _runs(zone):
        if b + 1 >= len(d):
            d.iloc[a:], accum.iloc[a:] = 0.0, 0.0
        elif a > 0:
            d.iloc[b + 1] = logt.iloc[b + 1] - logt.iloc[a - 1]
            d.iloc[a:b + 1], accum.iloc[a:b + 1] = 0.0, 0.0
            accum.iloc[b + 1] = b - a + 2
    return pd.DataFrame({"gen1_oi": o1, "total_oi": total,
                         "roll_neutral": np.exp(logt.iloc[0] + d.cumsum()), "accum_days": accum})
