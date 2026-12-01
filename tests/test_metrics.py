import numpy as np
import pandas as pd

from rollkit.metrics import rcr, sfar


def test_rcr_detects_injected_jumps():
    n = 1500
    x = pd.Series(np.random.default_rng(0).normal(0, 1, n))
    zone = pd.Series(False, index=x.index)
    zone.iloc[100::60] = True
    clean = rcr(x, zone, n_perm=300)
    assert 0.7 < clean["RCR"] < 1.3 and clean["p_value"] > 0.05
    jumped = x.copy()
    jumped[zone] += 8.0
    dirty = rcr(jumped, zone, n_perm=300)
    assert dirty["RCR"] > 3 and dirty["p_value"] < 0.01


def test_sfar_flags_level_shifts_at_rolls():
    n = 1500
    rng = np.random.default_rng(0)
    zone = pd.Series(False, index=range(n))
    zone.iloc[100::60] = True
    base = np.cumsum(rng.normal(0, 0.005, n))
    clean = pd.Series(np.exp(base + 14))
    dirty = pd.Series(np.exp(base + 14 + 0.3 * zone.cumsum().values % 2))  # on/off jumps
    assert sfar(clean, zone)["SFAR"] < 2
    assert sfar(dirty, zone)["SFAR"] > 3
