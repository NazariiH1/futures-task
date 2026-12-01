import numpy as np
import pytest

from rollkit.prices import build_continuous_price, distortion_report
from rollkit.roll import held_contract


def test_panama_has_no_roll_jump(setup):
    wide, cp, rolls, pa = setup
    held = held_contract(rolls, wide.index)
    px = build_continuous_price(wide, cp, held)
    assert np.allclose(px["panama"].diff().values[1:], np.diff(pa))   # true point changes
    assert px["panama"].iloc[-1] == px["held_px"].iloc[-1]            # anchored at latest
    k = wide.index.get_loc(rolls.iloc[0]["G"])
    assert px["raw_gen1"].diff().iloc[k] == pytest.approx(np.diff(pa)[k - 1] - 2.0)  # raw jumps
    rep = distortion_report(px)
    assert rep.loc["panama", "max_point_change_error"] < 1e-9
    assert rep.loc["raw_gen1", "max_point_change_error"] == pytest.approx(2.0, abs=1e-9)
