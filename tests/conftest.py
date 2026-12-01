"""Shared synthetic data: the right answer is known by construction."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rollkit.data import contract_panel  # noqa: E402
from rollkit.roll import RollConfig, detect_rolls  # noqa: E402


def synthetic(n=60, switch_at=40, roll=(20, 25), total=1000.0, gap=-2.0, hump=0.15):
    """Contracts H24 -> M24. OI migrates linearly over `roll` days with a transient hump,
    M24 trades at H24 + gap and moves one-for-one with it."""
    days = pd.bdate_range("2024-01-01", periods=n)
    i = np.arange(n)
    pa = 100 + np.cumsum(np.random.default_rng(1).normal(0, 0.3, n))
    pb = pa + gap
    share = np.clip((i - roll[0]) / (roll[1] - roll[0]), 0, 1) * 0.98 + 0.01
    bump = 1 + np.where((i >= roll[0]) & (i <= roll[1]), hump, 0.0)
    oi_a, oi_b = total * bump * (1 - share), total * bump * share
    before = i < switch_at
    cols = {}
    for f, va, vb in [("PX_LAST", pa, pb), ("PX_HIGH", pa, pb), ("PX_LOW", pa, pb),
                      ("PX_VOLUME", oi_a / 2, oi_b / 2), ("OPEN_INT", oi_a, oi_b)]:
        cols[(f, 1)] = np.where(before, va, vb)
        cols[(f, 2)] = np.where(before, vb, 1.0)
    cols[("TICKER", 1)] = np.where(before, "TYH24", "TYM24")
    cols[("TICKER", 2)] = np.where(before, "TYM24", "TYU24")
    cols[("AGG_OI", 0)] = oi_a + oi_b
    wide = pd.DataFrame(cols, index=days)
    wide.columns = pd.MultiIndex.from_tuples(wide.columns)
    return wide, pa


@pytest.fixture
def setup():
    wide, pa = synthetic()
    cp = contract_panel(wide)
    rolls = detect_rolls(wide, cp, "TY", RollConfig())
    return wide, cp, rolls, pa
